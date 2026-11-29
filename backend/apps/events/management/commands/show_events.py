from django.core.management.base import BaseCommand

from apps.events.models import Event


class Command(BaseCommand):
    help = 'Print the most recent events with their delivery attempts.'

    def add_arguments(self, parser):
        parser.add_argument('--limit', type=int, default=10)

    def handle(self, *args, **options):
        events = Event.objects.defer('body').prefetch_related('attempts')[: options['limit']]
        for event in events:
            self.stdout.write('%s  %-10s %-14s attempts=%d  next=%s' % (
                event.received_at.strftime('%H:%M:%S'), event.status, event.event_type or '-',
                event.attempt_count, event.next_attempt_at.strftime('%H:%M:%S') if event.next_attempt_at else '-',
            ))
            for attempt in event.attempts.all():
                self.stdout.write('    #%d %-16s %-4s %5dms  %s' % (
                    attempt.attempt_number, attempt.outcome, attempt.status_code or '-',
                    attempt.duration_ms, attempt.error_message,
                ))
