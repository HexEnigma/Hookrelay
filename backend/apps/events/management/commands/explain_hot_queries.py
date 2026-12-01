from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db.models import Count
from django.utils import timezone

from apps.events.models import Event
from apps.projects.models import Project


class Command(BaseCommand):
    help = 'Print PostgreSQL execution plans for the busiest queries.'

    def add_arguments(self, parser):
        parser.add_argument('--project', required=True, help='project id (uuid)')

    def handle(self, *args, **options):
        project = Project.objects.filter(pk=options['project']).first()
        if project is None:
            raise CommandError('Unknown project id.')
        endpoint = project.endpoints.first()
        now = timezone.now()
        queries = {
            'events list, newest 25': Event.objects.filter(project=project).order_by('-received_at', '-id')[:25],
            'failed tab, newest 25': Event.objects.filter(project=project, status='failed').order_by('-received_at', '-id')[:25],
            'dashboard counts, last 24 h': Event.objects.filter(project=project, received_at__gte=now - timedelta(hours=24)).values('status').annotate(n=Count('id')).order_by(),
            'sweeper: due events': Event.objects.filter(status__in=['pending', 'retrying'], next_attempt_at__lte=now).order_by('next_attempt_at')[:50],
            'duplicate check': Event.objects.filter(endpoint=endpoint, source_event_id='does-not-exist'),
        }
        for name, queryset in queries.items():
            self.stdout.write('\n=== ' + name)
            self.stdout.write(queryset.explain(analyze=True))
