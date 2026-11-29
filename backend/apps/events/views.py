import base64
import hashlib
import json
import uuid

from django.db import transaction
from django.db.models import CharField, Q
from django.db.models.functions import Cast
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import generics, serializers, status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.audit.services import record_audit
from apps.delivery.enqueue import enqueue_delivery
from apps.projects.models import Endpoint, Project

from .models import Event
from .serializers import AttemptSerializer, EventDetailSerializer, EventSummarySerializer

STATUS_VALUES = {value for value, _ in Event.Status.choices}
VERIFICATION_VALUES = {value for value, _ in Event.Verification.choices}


def _owned_events(user):
    # The only door to event rows: an event is reachable only through a project the user owns.
    return Event.objects.filter(project__owner=user)


def _parse_time(params, name):
    raw = params.get(name)
    if not raw:
        return None
    value = parse_datetime(raw)
    if value is None:
        raise ValidationError({name: ['Use an ISO 8601 date and time.']})
    return timezone.make_aware(value) if timezone.is_naive(value) else value


def _apply_filters(queryset, params):
    statuses = [item for item in (params.get('status') or '').split(',') if item]
    unknown = [item for item in statuses if item not in STATUS_VALUES]
    if unknown:
        raise ValidationError({'status': ['Unknown status: ' + ', '.join(unknown)]})
    if statuses:
        queryset = queryset.filter(status__in=statuses)

    endpoint = params.get('endpoint')
    if endpoint:
        try:
            uuid.UUID(endpoint)
        except ValueError:
            raise ValidationError({'endpoint': ['Not a valid id.']})
        queryset = queryset.filter(endpoint_id=endpoint)

    if params.get('event_type'):
        queryset = queryset.filter(event_type=params['event_type'])
    verification = params.get('verification_status')
    if verification:
        if verification not in VERIFICATION_VALUES:
            raise ValidationError({'verification_status': ['Unknown value.']})
        queryset = queryset.filter(verification_status=verification)

    start, end = _parse_time(params, 'from'), _parse_time(params, 'to')
    if start:
        queryset = queryset.filter(received_at__gte=start)
    if end:
        queryset = queryset.filter(received_at__lte=end)

    term = (params.get('q') or '').strip()
    if term:
        queryset = queryset.annotate(id_text=Cast('id', output_field=CharField())).filter(
            Q(event_type__icontains=term) | Q(source_event_id__icontains=term) | Q(id_text__istartswith=term)
        )
    return queryset


def _encode_cursor(event):
    raw = event.received_at.isoformat() + '|' + str(event.id)
    return base64.urlsafe_b64encode(raw.encode()).decode()


def _decode_cursor(value):
    try:
        raw = base64.urlsafe_b64decode(value.encode()).decode()
        stamp, identifier = raw.split('|')
        parsed = parse_datetime(stamp)
        if parsed is None:
            raise ValueError
        return parsed, uuid.UUID(identifier)
    except Exception:
        raise ValidationError({'cursor': ['Invalid cursor.']})


class EventListView(APIView):
    """Keyset pagination: stable and fast even while new events keep arriving."""

    def get(self, request, project_id):
        project = get_object_or_404(Project, pk=project_id, owner=request.user)
        params = request.query_params
        try:
            limit = int(params.get('limit', 25))
        except ValueError:
            raise ValidationError({'limit': ['Must be a number.']})
        if not 1 <= limit <= 100:
            raise ValidationError({'limit': ['Must be between 1 and 100.']})

        queryset = Event.objects.filter(project=project).select_related('endpoint').defer('body', 'headers')
        queryset = _apply_filters(queryset, params)
        if params.get('cursor'):
            stamp, identifier = _decode_cursor(params['cursor'])
            queryset = queryset.filter(Q(received_at__lt=stamp) | Q(received_at=stamp, id__lt=identifier))

        rows = list(queryset.order_by('-received_at', '-id')[: limit + 1])
        has_more = len(rows) > limit
        rows = rows[:limit]
        return Response({
            'results': EventSummarySerializer(rows, many=True).data,
            'next': _encode_cursor(rows[-1]) if has_more else None,
        })


class EventDetailView(generics.RetrieveAPIView):
    serializer_class = EventDetailSerializer

    def get_queryset(self):
        return _owned_events(self.request.user).select_related('endpoint').prefetch_related('attempts')


class EventAttemptsView(APIView):
    def get(self, request, pk):
        event = get_object_or_404(_owned_events(request.user), pk=pk)
        return Response({'results': AttemptSerializer(event.attempts.all(), many=True).data})


class ReplayView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'replay'

    def post(self, request, pk):
        found = get_object_or_404(_owned_events(request.user).select_related('project'), pk=pk)
        with transaction.atomic():
            # Lock the row so two simultaneous replays cannot both pass the status check.
            event = Event.objects.select_for_update().get(pk=found.pk)
            if event.status not in (Event.Status.FAILED, Event.Status.DELIVERED):
                raise _conflict('This event is already queued, in progress or was rejected.')
            if event.status == Event.Status.DELIVERED and request.data.get('confirm') is not True:
                raise serializers.ValidationError(
                    {'confirm': ['Confirm the replay of an event that was already delivered.']}
                )
            previous = event.status
            event.status = Event.Status.PENDING
            event.run_attempts = 0
            event.run_trigger = Event.Trigger.REPLAY
            event.next_attempt_at = timezone.now()
            event.locked_until = None
            event.save(update_fields=['status', 'run_attempts', 'run_trigger', 'next_attempt_at', 'locked_until'])
        record_audit(
            request.user, 'event.replayed', project=found.project, target_type='event',
            target_id=found.pk, metadata={'previous_status': previous}, request=request,
        )
        enqueue_delivery(found.pk)
        return Response({'status': 'pending'}, status=status.HTTP_202_ACCEPTED)


class SendTestView(APIView):
    """Creates a synthetic event for an endpoint so a user can check delivery without waiting for a provider."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'send_test'

    def post(self, request, pk):
        endpoint = get_object_or_404(
            Endpoint.objects.select_related('project'), pk=pk, project__owner=request.user
        )
        body = json.dumps({'message': 'Test event from HookRelay'}).encode()
        event = Event.objects.create(
            project=endpoint.project,
            endpoint=endpoint,
            event_type='hookrelay.test',
            verification_status=Event.Verification.VERIFIED,
            headers={'content-type': 'application/json'},
            content_type='application/json',
            body=body,
            body_size=len(body),
            body_sha256=hashlib.sha256(body).hexdigest(),
            status=Event.Status.PENDING,
            run_trigger=Event.Trigger.TEST,
            next_attempt_at=timezone.now(),
        )
        record_audit(
            request.user, 'endpoint.test_sent', project=endpoint.project, target_type='endpoint',
            target_id=endpoint.pk, request=request,
        )
        enqueue_delivery(event.pk)
        return Response({'event_id': str(event.pk)}, status=status.HTTP_202_ACCEPTED)


def _conflict(message):
    from apps.core.exceptions import Conflict

    return Conflict(message)
