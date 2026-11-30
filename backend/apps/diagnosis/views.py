from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import Throttled
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import record_audit
from apps.core.exceptions import Conflict
from apps.events.models import Event

from .enqueue import enqueue_diagnosis
from .models import AIDiagnosis
from .rules import analyse, fingerprint

PENDING_TIMEOUT = timedelta(minutes=2)


def present(diagnosis, current_fingerprint):
    return {
        'id': str(diagnosis.id),
        'event_id': str(diagnosis.event_id),
        'status': diagnosis.status,
        'source': diagnosis.source,
        'created_at': diagnosis.created_at,
        'result': diagnosis.result,
        'failure_class': diagnosis.failure_class,
        'stale': diagnosis.fingerprint != current_fingerprint,  # new attempts happened since
    }


class DiagnosisView(APIView):
    def _event(self, request, pk):
        queryset = Event.objects.filter(project__owner=request.user).prefetch_related('attempts')
        return get_object_or_404(queryset, pk=pk)

    def get(self, request, pk):
        event = self._event(request, pk)
        diagnosis = AIDiagnosis.objects.filter(event=event).first()  # newest first
        if diagnosis is None:
            return Response({'error': {'code': 'not_found', 'message': 'Not found.', 'fields': {}}}, status=404)
        if diagnosis.status == AIDiagnosis.Status.PENDING and timezone.now() - diagnosis.created_at > PENDING_TIMEOUT:
            # The worker never picked it up (for example the queue was down): let the user retry.
            diagnosis.status = AIDiagnosis.Status.ERROR
            diagnosis.error_message = 'Timed out waiting for a worker.'
            diagnosis.save(update_fields=['status', 'error_message'])
        return Response(present(diagnosis, fingerprint(list(event.attempts.all()))))

    def post(self, request, pk):
        event = self._event(request, pk)
        if event.status != Event.Status.FAILED:
            raise Conflict('Only failed events can be diagnosed.')
        attempts = list(event.attempts.all())
        current = fingerprint(attempts)

        existing = AIDiagnosis.objects.filter(event=event, fingerprint=current).first()
        if existing and existing.status != AIDiagnosis.Status.ERROR:
            # Same failure facts as before: serve the stored answer, no new work, no new cost.
            code = status.HTTP_200_OK if existing.status == AIDiagnosis.Status.READY else status.HTTP_202_ACCEPTED
            return Response(present(existing, current), status=code)

        since = timezone.now() - timedelta(hours=24)
        used = AIDiagnosis.objects.filter(requested_by=request.user, created_at__gte=since).count()
        if used >= settings.AI_DAILY_QUOTA:
            raise Throttled(detail='Daily diagnosis limit reached.')

        if existing:  # a failed earlier run: try again on the same row
            diagnosis = existing
            diagnosis.status = AIDiagnosis.Status.PENDING
            diagnosis.error_message = ''
            diagnosis.requested_by = request.user
            diagnosis.save(update_fields=['status', 'error_message', 'requested_by'])
        else:
            try:
                diagnosis = AIDiagnosis.objects.create(
                    event=event, fingerprint=current, requested_by=request.user,
                    failure_class=analyse(attempts)['failure_class'],
                )
            except IntegrityError:  # two requests raced; the other one won
                diagnosis = AIDiagnosis.objects.get(event=event, fingerprint=current)
                return Response(present(diagnosis, current), status=status.HTTP_202_ACCEPTED)
        record_audit(
            request.user, 'event.diagnosis_requested', project=event.project, target_type='event',
            target_id=event.pk, request=request,
        )
        enqueue_diagnosis(diagnosis.pk)
        return Response(present(diagnosis, current), status=status.HTTP_202_ACCEPTED)
