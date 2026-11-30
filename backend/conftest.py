import hashlib
import socket

import pytest
from cryptography.fernet import Fernet
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken


@pytest.fixture(autouse=True)
def _isolated_settings(settings):
    cache.clear()
    settings.FIELD_ENCRYPTION_KEY = Fernet.generate_key().decode()
    settings.ALLOW_PRIVATE_DESTINATIONS = False
    settings.AI_PROVIDER = 'mock'


@pytest.fixture(autouse=True)
def fake_dns(monkeypatch):
    """Maps hostnames to IP lists. Unknown hosts resolve to a public address."""
    mapping = {}

    def fake_resolve(host, port):
        results = []
        for ip in mapping.get(host, ['93.184.216.34']):
            family = socket.AF_INET6 if ':' in ip else socket.AF_INET
            results.append((family, socket.SOCK_STREAM, 6, '', (ip, port)))
        return results

    monkeypatch.setattr('apps.core.ssrf._resolve', fake_resolve)
    return mapping


@pytest.fixture
def make_user(db):
    counter = {'n': 0}

    def _make(email=None, password='a-long-password-123'):
        counter['n'] += 1
        return get_user_model().objects.create_user(
            email=email or 'user{}@example.com'.format(counter['n']),
            password=password,
            display_name='Test User',
        )

    return _make


@pytest.fixture
def auth_client(make_user):
    def _client(user=None):
        user = user or make_user()
        client = APIClient()
        token = RefreshToken.for_user(user).access_token
        client.credentials(HTTP_AUTHORIZATION='Bearer ' + str(token))
        client.user = user
        return client

    return _client


@pytest.fixture
def make_project(make_user):
    from apps.projects.models import Project

    def _make(owner=None, name='my-shop'):
        return Project.objects.create(owner=owner or make_user(), name=name)

    return _make


@pytest.fixture
def make_endpoint(make_project):
    from apps.core.crypto import encrypt
    from apps.projects.models import Endpoint

    def _make(project=None, **overrides):
        defaults = dict(
            project=project or make_project(),
            name='GitHub pushes',
            provider='github',
            verification_mode='github',
            inbound_secret_enc=encrypt('gh-secret'),
            destination_url='https://example.com/webhooks',
            outbound_signing_secret_enc=encrypt('whsec_test'),
            timeout_seconds=15,
            max_attempts=6,
        )
        defaults.update(overrides)
        return Endpoint.objects.create(**defaults)

    return _make


@pytest.fixture
def make_event(make_endpoint):
    from apps.events.models import Event

    def _make(endpoint=None, body=b'{"ref": "refs/heads/main"}', **overrides):
        endpoint = endpoint or make_endpoint()
        defaults = dict(
            project=endpoint.project,
            endpoint=endpoint,
            event_type='push',
            verification_status='verified',
            headers={'x-github-event': 'push'},
            content_type='application/json',
            body=body,
            body_size=len(body),
            body_sha256=hashlib.sha256(body).hexdigest(),
            status='pending',
            next_attempt_at=timezone.now(),
        )
        defaults.update(overrides)
        return Event.objects.create(**defaults)

    return _make


@pytest.fixture
def make_failed_event(make_event):
    from apps.events.models import DeliveryAttempt

    def _make(endpoint=None, statuses=(503, 503), **overrides):
        event = make_event(
            endpoint, status='failed', next_attempt_at=None,
            attempt_count=len(statuses), run_attempts=len(statuses), **overrides,
        )
        for number, code in enumerate(statuses, start=1):
            DeliveryAttempt.objects.create(
                event=event, attempt_number=number, started_at=timezone.now(), duration_ms=100,
                destination_host='example.com', status_code=code, outcome='http_error',
                response_snippet='Service Unavailable', retryable=True,
            )
        return event

    return _make
