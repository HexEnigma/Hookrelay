from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from apps.projects.models import Project

from .models import Event


@shared_task(name='events.purge_old_events', ignore_result=True)
def purge_old_events():
    now = timezone.now()
    removed = 0
    for project in Project.objects.only('id', 'retention_days').iterator():
        cutoff = now - timedelta(days=project.retention_days)
        deleted, _ = Event.objects.filter(project=project, received_at__lt=cutoff).delete()
        removed += deleted
    return removed
