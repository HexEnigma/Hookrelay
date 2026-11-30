from datetime import timedelta

from django.db.models import Avg, Count, Q
from django.db.models.functions import TruncDay, TruncHour
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.projects.models import Project

from .models import DeliveryAttempt, Event
from .serializers import EventSummarySerializer

RANGES = {'24h': timedelta(hours=24), '7d': timedelta(days=7), '30d': timedelta(days=30)}


def _range(params):
    name = params.get('range', '24h')
    if name not in RANGES:
        raise ValidationError({'range': ['Use 24h, 7d or 30d.']})
    return name, RANGES[name]


class SummaryView(APIView):
    def get(self, request, project_id):
        project = get_object_or_404(Project, pk=project_id, owner=request.user)
        name, span = _range(request.query_params)
        since = timezone.now() - span
        events = Event.objects.filter(project=project, received_at__gte=since)
        counts = events.aggregate(
            total=Count('id'),
            delivered=Count('id', filter=Q(status=Event.Status.DELIVERED)),
            failed=Count('id', filter=Q(status=Event.Status.FAILED)),
            retrying=Count('id', filter=Q(status__in=[Event.Status.RETRYING, Event.Status.IN_PROGRESS])),
            pending=Count('id', filter=Q(status=Event.Status.PENDING)),
            rejected=Count('id', filter=Q(status=Event.Status.REJECTED)),
        )
        average = DeliveryAttempt.objects.filter(
            event__project=project, event__received_at__gte=since, outcome='success'
        ).aggregate(value=Avg('duration_ms'))['value']
        terminal = counts['delivered'] + counts['failed']
        recent_failed = (
            events.filter(status=Event.Status.FAILED)
            .select_related('endpoint').defer('body', 'headers').order_by('-received_at')[:5]
        )
        return Response({
            'range': name,
            **counts,
            # Rejected and still-queued events are not outcomes, so they stay out of the rate.
            'success_rate': counts['delivered'] / terminal if terminal else None,
            'avg_delivery_ms': round(average) if average is not None else None,
            'recent_failed': EventSummarySerializer(recent_failed, many=True).data,
        })


class TimeseriesView(APIView):
    def get(self, request, project_id):
        project = get_object_or_404(Project, pk=project_id, owner=request.user)
        name, _ = _range(request.query_params)
        hourly = name == '24h'
        step = timedelta(hours=1) if hourly else timedelta(days=1)
        buckets = 24 if hourly else (7 if name == '7d' else 30)
        now = timezone.now()
        floor = now.replace(minute=0, second=0, microsecond=0) if hourly else now.replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        end = floor + step
        start = end - step * buckets
        truncate = TruncHour if hourly else TruncDay
        rows = (
            Event.objects.filter(project=project, received_at__gte=start, received_at__lt=end)
            .annotate(bucket=truncate('received_at'))
            .values('bucket')
            .annotate(
                received=Count('id'),
                delivered=Count('id', filter=Q(status=Event.Status.DELIVERED)),
                failed=Count('id', filter=Q(status=Event.Status.FAILED)),
            )
            .order_by('bucket')
        )
        by_bucket = {row['bucket']: row for row in rows}
        points = []
        for index in range(buckets):  # empty buckets are included so the chart has no gaps
            moment = start + step * index
            row = by_bucket.get(moment)
            points.append({
                't': moment.isoformat().replace('+00:00', 'Z'),
                'received': row['received'] if row else 0,
                'delivered': row['delivered'] if row else 0,
                'failed': row['failed'] if row else 0,
            })
        return Response({'range': name, 'bucket': 'hour' if hourly else 'day', 'points': points})
