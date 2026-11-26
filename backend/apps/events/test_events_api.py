from datetime import timedelta

import pytest
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.events.models import DeliveryAttempt, Event


@pytest.fixture
def owned(auth_client, make_project, make_endpoint):
    client = auth_client()
    project = make_project(owner=client.user)
    return client, project, make_endpoint(project)


@pytest.fixture
def enqueued(monkeypatch):
    calls = []
    monkeypatch.setattr('apps.events.views.enqueue_delivery', lambda event_id: calls.append(str(event_id)))
    return calls


@pytest.mark.django_db
def test_list_uses_stable_cursor_pagination(owned, make_event):
    client, project, endpoint = owned
    now = timezone.now()
    for minutes in range(25):
        make_event(endpoint, received_at=now - timedelta(minutes=minutes))
    url = '/api/v1/projects/%s/events/' % project.id
    first = client.get(url + '?limit=10').json()
    second = client.get(url + '?limit=10&cursor=' + first['next']).json()
    third = client.get(url + '?limit=10&cursor=' + second['next']).json()
    ids = [row['id'] for page in (first, second, third) for row in page['results']]
    assert [len(first['results']), len(second['results']), len(third['results'])] == [10, 10, 5]
    assert third['next'] is None and len(set(ids)) == 25  # no overlaps, no gaps
    times = [row['received_at'] for page in (first, second, third) for row in page['results']]
    assert times == sorted(times, reverse=True)
    assert 'endpoint_name' in first['results'][0] and 'body' not in first['results'][0]


@pytest.mark.django_db
def test_list_filters_and_validation(owned, make_event):
    client, project, endpoint = owned
    make_event(endpoint, status='failed', event_type='push')
    make_event(endpoint, status='delivered', event_type='issues', source_event_id='abc-123')
    make_event(endpoint, status='retrying', event_type='push', received_at=timezone.now() - timedelta(days=3))
    url = '/api/v1/projects/%s/events/' % project.id
    assert len(client.get(url + '?status=failed').json()['results']) == 1
    assert len(client.get(url + '?status=failed,retrying').json()['results']) == 2
    assert len(client.get(url + '?q=issu').json()['results']) == 1
    assert len(client.get(url + '?q=ABC-1').json()['results']) == 1
    since = (timezone.now() - timedelta(days=1)).isoformat().replace('+00:00', 'Z')
    assert len(client.get(url + '?from=' + since).json()['results']) == 2
    for bad in ('?status=bogus', '?limit=0', '?limit=500', '?cursor=garbage', '?from=yesterday', '?endpoint=nope'):
        response = client.get(url + bad)
        assert response.status_code == 400, bad
        assert response.json()['error']['code'] == 'validation_error'


@pytest.mark.django_db
def test_detail_decodes_the_body_and_lists_attempts(owned, make_event):
    client, project, endpoint = owned
    event = make_event(endpoint, body=b'{"ref": "main"}', status='failed')
    DeliveryAttempt.objects.create(
        event=event, attempt_number=1, started_at=timezone.now(), outcome='http_error',
        status_code=503, duration_ms=120, response_snippet='Service Unavailable',
    )
    detail = client.get('/api/v1/events/%s/' % event.id).json()
    assert detail['body_json'] == {'ref': 'main'} and detail['body_text'] == '{"ref": "main"}'
    assert detail['attempts'][0]['status_code'] == 503 and detail['project_id'] == str(project.id)
    attempts = client.get('/api/v1/events/%s/attempts/' % event.id).json()['results']
    assert [attempt['attempt_number'] for attempt in attempts] == [1]


@pytest.mark.django_db
def test_binary_and_rejected_bodies_are_handled(owned, make_event):
    client, project, endpoint = owned
    binary = make_event(endpoint, body=b'\xff\xfe\x00')
    rejected = make_event(endpoint, body=b'', status='rejected', verification_status='failed')
    for event in (binary, rejected):
        detail = client.get('/api/v1/events/%s/' % event.id).json()
        assert detail['body_text'] is None and detail['body_json'] is None


@pytest.mark.django_db
def test_replay_rules(owned, make_event, enqueued):
    client, project, endpoint = owned
    failed = make_event(endpoint, status='failed', next_attempt_at=None, attempt_count=3, run_attempts=3)
    response = client.post('/api/v1/events/%s/replay/' % failed.id, {}, format='json')
    assert response.status_code == 202 and response.json() == {'status': 'pending'}
    failed.refresh_from_db()
    assert (failed.status, failed.run_attempts, failed.run_trigger) == ('pending', 0, 'replay')
    assert failed.attempt_count == 3 and failed.next_attempt_at is not None
    assert enqueued == [str(failed.id)]
    assert AuditLog.objects.filter(action='event.replayed', target_id=str(failed.id), user=client.user).exists()
    # replaying again while it is queued is refused
    assert client.post('/api/v1/events/%s/replay/' % failed.id, {}, format='json').status_code == 409

    delivered = make_event(endpoint, status='delivered', next_attempt_at=None)
    url = '/api/v1/events/%s/replay/' % delivered.id
    assert client.post(url, {}, format='json').status_code == 400  # needs confirmation
    assert client.post(url, {'confirm': True}, format='json').status_code == 202
    rejected = make_event(endpoint, status='rejected', body=b'')
    assert client.post('/api/v1/events/%s/replay/' % rejected.id, {}, format='json').status_code == 409


@pytest.mark.django_db
def test_other_users_get_404_everywhere(owned, auth_client, make_event, enqueued):
    _, project, endpoint = owned
    event = make_event(endpoint, status='failed')
    intruder = auth_client()
    for method, url in [
        ('get', '/api/v1/projects/%s/events/' % project.id),
        ('get', '/api/v1/events/%s/' % event.id),
        ('get', '/api/v1/events/%s/attempts/' % event.id),
        ('post', '/api/v1/events/%s/replay/' % event.id),
    ]:
        response = getattr(intruder, method)(url) if method == 'get' else intruder.post(url, {}, format='json')
        assert response.status_code == 404, url
    event.refresh_from_db()
    assert event.status == 'failed' and enqueued == []
