import hashlib

from django.conf import settings
from django.core.exceptions import RequestDataTooBig
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from apps.core import ratelimit
from apps.core.crypto import decrypt
from apps.core.errors import error_response
from apps.delivery.enqueue import enqueue_delivery
from apps.events.models import Event
from apps.projects.models import Endpoint

from .metadata import extract_metadata, safe_headers
from .verifiers import VERIFIERS


from apps.core.network import client_ip

def verify_request(endpoint, headers, body):
    mode = endpoint.verification_mode
    if mode == Endpoint.VerificationMode.NONE:
        return Event.Verification.UNVERIFIED
    verifier = VERIFIERS.get(mode)
    if verifier is None or not endpoint.inbound_secret_enc:
        return Event.Verification.FAILED
    ok = verifier(decrypt(endpoint.inbound_secret_enc), body, headers)
    return Event.Verification.VERIFIED if ok else Event.Verification.FAILED


def _duplicate(event_id):
    return JsonResponse({'id': str(event_id), 'status': 'duplicate'}, status=200)


@csrf_exempt
def ingest(request, token):
    """Receive a webhook. The event is committed to PostgreSQL BEFORE we answer 2xx."""
    if request.method != 'POST':
        return error_response('method_not_allowed', 'Use POST.', 405)

    endpoint = Endpoint.objects.select_related('project').filter(receive_token=token).first()
    if endpoint is None:
        return error_response('not_found', 'Not found.', 404)
    if not endpoint.is_active:
        return error_response('endpoint_inactive', 'This endpoint is not receiving events.', 410)

    ip = client_ip(request)
    allowed_endpoint = ratelimit.hit('ingest:ep:' + str(endpoint.id), settings.INGEST_RATE_PER_ENDPOINT)
    allowed_ip = ratelimit.hit('ingest:ip:' + ip, settings.INGEST_RATE_PER_IP) if ip else True
    if not (allowed_endpoint and allowed_ip):
        response = error_response('rate_limited', 'Too many requests.', 429)
        response['Retry-After'] = '60'
        return response

    limit = settings.MAX_BODY_BYTES
    try:
        declared = int(request.META.get('CONTENT_LENGTH') or 0)
    except ValueError:
        declared = 0
    if declared > limit:
        return error_response('payload_too_large', 'The request body is too large.', 413)
    try:
        body = request.body
    except RequestDataTooBig:
        return error_response('payload_too_large', 'The request body is too large.', 413)
    if len(body) > limit:
        return error_response('payload_too_large', 'The request body is too large.', 413)
    if not body:
        return error_response('validation_error', 'The request body is empty.', 400)

    verification = verify_request(endpoint, request.headers, body)
    common = {
        'project': endpoint.project,
        'endpoint': endpoint,
        'headers': safe_headers(request.headers),
        'content_type': (request.META.get('CONTENT_TYPE') or '')[:200],
        'body_size': len(body),
        'body_sha256': hashlib.sha256(body).hexdigest(),
        'source_ip': ip,
    }

    if verification == Event.Verification.FAILED:
        # Record that a request was refused (so a wrong secret is easy to spot), but keep no payload.
        Event.objects.create(
            **common, body=b'', verification_status=Event.Verification.FAILED, status=Event.Status.REJECTED
        )
        return error_response('invalid_signature', 'The request signature could not be verified.', 401)

    source_id, event_type = extract_metadata(endpoint.provider, request.headers, body)
    if source_id:
        existing = Event.objects.filter(endpoint=endpoint, source_event_id=source_id).only('id').first()
        if existing:
            return _duplicate(existing.id)

    try:
        with transaction.atomic():
            event = Event.objects.create(
                **common,
                body=body,
                source_event_id=source_id,
                event_type=event_type,
                verification_status=verification,
                status=Event.Status.PENDING,
                next_attempt_at=timezone.now(),
            )
    except IntegrityError:
        # Two copies of the same event arrived at the same instant; the database constraint caught it.
        existing = Event.objects.filter(endpoint=endpoint, source_event_id=source_id).only('id').first()
        if existing:
            return _duplicate(existing.id)
        raise

    enqueue_delivery(event.id)  # best effort: the sweeper recovers the event if this fails
    return JsonResponse({'id': str(event.id), 'status': 'accepted'}, status=202)
