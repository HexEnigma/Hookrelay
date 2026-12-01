import random
import uuid
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.core.crypto import encrypt
from apps.events.models import Event
from apps.projects.models import Endpoint, Project


class Command(BaseCommand):
    help = 'Create many demo events in one project (for performance checks and demos).'

    def add_arguments(self, parser):
        parser.add_argument('--email', required=True)
        parser.add_argument('--count', type=int, default=20000)
        parser.add_argument('--project', default='load-demo')

    def handle(self, *args, **options):
        user = get_user_model().objects.filter(email=options['email'].lower()).first()
        if user is None:
            raise CommandError('No user with that email.')
        project, _ = Project.objects.get_or_create(owner=user, name=options['project'])
        endpoint = Endpoint.objects.filter(project=project).first() or Endpoint.objects.create(
            project=project, name='Seeded', provider='generic', verification_mode='none',
            destination_url='https://example.com/hook', outbound_signing_secret_enc=encrypt('whsec_seed'),
        )
        rng, now = random.Random(7), timezone.now()
        statuses = ['delivered'] * 85 + ['failed'] * 8 + ['retrying'] * 3 + ['rejected'] * 4
        body = b'{"seed": true}'
        total, batch = 0, []
        for _ in range(options['count']):
            status = rng.choice(statuses)
            received = now - timedelta(seconds=rng.randint(0, 30 * 86400))
            batch.append(Event(
                project=project, endpoint=endpoint, received_at=received, source_event_id=uuid.uuid4().hex,
                event_type=rng.choice(['push', 'issues', 'ping']), status=status,
                verification_status='failed' if status == 'rejected' else 'unverified',
                content_type='application/json', body=b'' if status == 'rejected' else body,
                body_size=len(body), attempt_count=0 if status == 'rejected' else 1,
                run_attempts=0 if status == 'rejected' else 1,
                next_attempt_at=now + timedelta(minutes=5) if status == 'retrying' else None,
                delivered_at=received if status == 'delivered' else None,
            ))
            if len(batch) == 2000:
                Event.objects.bulk_create(batch)
                total += len(batch)
                batch = []
        Event.objects.bulk_create(batch)
        total += len(batch)
        self.stdout.write('Created %d events in project "%s" (%s).' % (total, project.name, project.pk))
