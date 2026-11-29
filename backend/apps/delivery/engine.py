import logging
import time
from datetime import timedelta
from urllib.parse import urlsplit

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from apps.core.crypto import decrypt
from apps.core.ssrf import DestinationNotAllowed, validate_destination_url
from apps.events.models import DeliveryAttempt, Event

from .retry import is_retryable, next_delay_seconds, parse_retry_after
from .sender import DeliveryResult, send
from .signing import sign

logger = logging.getLogger(__name__)

FORWARDED_HEADERS = ('x-github-event', 'x-github-delivery', 'x-github-hook-id')


def claim_event(event_id):
    """Atomically take ownership of one due event, or return None if someone else has it."""
    now = timezone.now()
    with transaction.atomic():
        event = (
            Event.objects.select_for_update(skip_locked=True, of=('self',))
            .select_related('endpoint')
            .filter(pk=event_id)
            .first()
        )
        if event is None:  # missing, or another worker holds the row lock right now
            return None
        waiting = event.status in (Event.Status.PENDING, Event.Status.RETRYING) and (
            event.next_attempt_at is None or event.next_attempt_at <= now
        )
        abandoned = (
            event.status == Event.Status.IN_PROGRESS
            and event.locked_until is not None
            and event.locked_until < now
        )
        if not (waiting or abandoned):
            return None
        event.status = Event.Status.IN_PROGRESS
        event.locked_until = now + timedelta(seconds=event.endpoint.timeout_seconds + 30)
        event.save(update_fields=['status', 'locked_until'])
        return event


def build_headers(event, endpoint, attempt_number, timestamp):
    body = bytes(event.body)
    headers = {
        'User-Agent': 'HookRelay/1.0',
        'Content-Type': event.content_type or 'application/octet-stream',
        'X-HookRelay-Event-Id': str(event.id),  # identical on every attempt: the idempotency key
        'X-HookRelay-Attempt': str(attempt_number),
        'X-HookRelay-Timestamp': timestamp,
        'X-HookRelay-Signature': sign(decrypt(endpoint.outbound_signing_secret_enc), timestamp, body),
    }
    if event.run_trigger != Event.Trigger.AUTO:
        headers['X-HookRelay-Replay'] = 'true'
    if event.source_event_id:
        headers['X-HookRelay-Source-Event-Id'] = event.source_event_id
    if event.event_type:
        headers['X-HookRelay-Source-Event-Type'] = event.event_type
    for name in FORWARDED_HEADERS:  # informational copies of the provider's own headers
        if name in (event.headers or {}):
            headers[name] = event.headers[name]
    if endpoint.destination_header_name and endpoint.destination_header_value_enc:
        headers[endpoint.destination_header_name] = decrypt(endpoint.destination_header_value_enc)
    return headers


def run_delivery(event_id):
    """One delivery attempt for one event. Safe to call any number of times: the claim decides."""
    event = claim_event(event_id)
    if event is None:
        return None
    endpoint = event.endpoint
    attempt_number = event.attempt_count + 1
    started = timezone.now()
    host = urlsplit(endpoint.destination_url).hostname or ''

    try:
        # The destination is checked again at send time: DNS answers can change after saving.
        addresses = validate_destination_url(endpoint.destination_url)
    except DestinationNotAllowed as exc:
        result = DeliveryResult(outcome='blocked', error_message=str(exc))
    else:
        try:
            headers = build_headers(event, endpoint, attempt_number, str(int(time.time())))
            result = send(endpoint.destination_url, bytes(event.body), headers, endpoint.timeout_seconds, addresses)
        except Exception as exc:  # a bug or a bad key must not leave the event stuck forever
            logger.exception('Unexpected error delivering event %s', event.id)
            result = DeliveryResult(
                outcome='connection_error', error_message='Internal error while delivering: ' + type(exc).__name__
            )

    _finalize(event, endpoint, attempt_number, started, host, result)
    return event.pk


def _finalize(event, endpoint, attempt_number, started, host, result):
    """Record the attempt and decide what happens next, in one short transaction."""
    now = timezone.now()
    success = result.outcome == 'success'
    retryable = False if success else is_retryable(result.outcome, result.status_code)
    try:
        with transaction.atomic():
            try:
                locked = Event.objects.select_for_update().get(pk=event.pk)
            except Event.DoesNotExist:
                return  # the project or endpoint was deleted while we were sending
            attempt = DeliveryAttempt(
                event=locked,
                attempt_number=attempt_number,
                trigger=locked.run_trigger,
                started_at=started,
                duration_ms=result.duration_ms,
                destination_host=host[:255],
                resolved_ip=result.resolved_ip,
                status_code=result.status_code,
                outcome=result.outcome,
                error_message=result.error_message[:500],
                response_headers=result.response_headers,
                response_snippet=result.response_snippet,
                retryable=retryable,
            )
            locked.attempt_count = attempt_number
            locked.run_attempts += 1
            locked.last_attempt_at = now
            locked.locked_until = None
            if success:
                locked.status = Event.Status.DELIVERED
                locked.delivered_at = now
                locked.next_attempt_at = None
            elif retryable and locked.run_attempts < endpoint.max_attempts:
                delay = next_delay_seconds(locked.run_attempts, parse_retry_after(result.retry_after))
                locked.status = Event.Status.RETRYING
                locked.next_attempt_at = now + timedelta(seconds=delay)
                attempt.scheduled_retry_at = locked.next_attempt_at
            else:
                locked.status = Event.Status.FAILED  # not retryable, or the attempts are used up
                locked.next_attempt_at = None
            attempt.save()
            locked.save(update_fields=[
                'status', 'attempt_count', 'run_attempts', 'last_attempt_at', 'locked_until',
                'delivered_at', 'next_attempt_at',
            ])
    except IntegrityError:
        # Another worker recorded the same attempt number first (an expired lock was reclaimed).
        logger.warning('Attempt %s of event %s was already recorded.', attempt_number, event.pk)


def due_event_ids(limit=50):
    """Events that should be delivered now, including ones abandoned by a crashed worker."""
    now = timezone.now()
    with transaction.atomic():
        rows = (
            Event.objects.select_for_update(skip_locked=True)
            .filter(
                Q(status__in=[Event.Status.PENDING, Event.Status.RETRYING], next_attempt_at__lte=now)
                | Q(status=Event.Status.IN_PROGRESS, locked_until__lt=now)
            )
            .order_by('next_attempt_at')
            .values_list('id', flat=True)[:limit]
        )
        return list(rows)
