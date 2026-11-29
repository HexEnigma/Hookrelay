import hashlib
import hmac
from datetime import timedelta
from uuid import UUID

import httpx
import pytest
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.delivery.engine import due_event_ids, run_delivery
from apps.delivery.enqueue import enqueue_delivery
from apps.delivery.tasks import sweep_due_events
from apps.events.models import DeliveryAttempt, Event
from apps.events.tasks import purge_old_events
from apps.projects.models import Project

DEST = 'https://93.184.216.34/webhooks'


def boom(*args, **kwargs):
    raise OSError('redis is down')


@pytest.mark.django_db
def test_end_to_end_ingest_outage_then_recovery(client, make_endpoint, respx_mock, monkeypatch):
    woken = []
    monkeypatch.setattr('apps.ingestion.views.enqueue_delivery', lambda event_id: woken.append(event_id))
    endpoint = make_endpoint(max_attempts=3)
    body = b'{"ref": "refs/heads/main"}'
    signature = 'sha256=' + hmac.new(b'gh-secret', body, hashlib.sha256).hexdigest()
    response = client.post(
        '/hooks/%s/' % endpoint.receive_token, data=body, content_type='application/json',
        HTTP_X_HUB_SIGNATURE_256=signature, HTTP_X_GITHUB_EVENT='push', HTTP_X_GITHUB_DELIVERY='flow-1',
    )
    assert response.status_code == 202
    event_id = woken[0]

    route = respx_mock.post(DEST).mock(side_effect=[httpx.Response(503, text='down'), httpx.Response(200, json={'ok': True})])
    run_delivery(event_id)  # attempt 1: the destination is down
    assert Event.objects.get(pk=event_id).status == 'retrying'
    Event.objects.filter(pk=event_id).update(next_attempt_at=timezone.now() - timedelta(seconds=1))  # time passes
    assert event_id in due_event_ids()
    run_delivery(event_id)  # attempt 2: it is back

    event = Event.objects.get(pk=event_id)
    assert event.status == 'delivered' and event.attempt_count == 2
    first, second = event.attempts.all()
    assert (first.status_code, second.status_code) == (503, 200)
    sent = [call.request for call in route.calls]
    assert sent[0].content == sent[1].content == body
    assert sent[0].headers['x-hookrelay-event-id'] == sent[1].headers['x-hookrelay-event-id'] == str(event_id)
    assert sent[1].headers['x-hookrelay-attempt'] == '2'


@pytest.mark.django_db
def test_sweeper_wakes_a_worker_for_each_due_event(make_event, monkeypatch):
    woken = []
    monkeypatch.setattr('apps.delivery.tasks.enqueue_delivery', lambda event_id: woken.append(event_id))
    due = make_event(next_attempt_at=timezone.now() - timedelta(seconds=5))
    make_event(status='delivered', next_attempt_at=None)
    assert sweep_due_events() == 1
    assert woken == [due.id]


def test_enqueue_failure_never_raises(monkeypatch):
    monkeypatch.setattr('apps.delivery.tasks.deliver_event.apply_async', boom)
    enqueue_delivery('any-id')  # must swallow the error; the sweeper is the safety net


@pytest.mark.django_db
def test_ingestion_still_answers_202_and_keeps_the_event_when_the_queue_is_down(client, make_endpoint, monkeypatch):
    monkeypatch.setattr('apps.delivery.tasks.deliver_event.apply_async', boom)
    endpoint = make_endpoint(provider='generic', verification_mode='none', inbound_secret_enc='')
    response = client.post('/hooks/%s/' % endpoint.receive_token, data=b'{"a": 1}', content_type='application/json')
    assert response.status_code == 202
    event = Event.objects.get()
    assert event.status == 'pending' and event.id in due_event_ids()  # the sweeper will find it


@pytest.mark.django_db
def test_purge_deletes_events_past_each_projects_retention(make_project, make_endpoint, make_event):
    now = timezone.now()
    short = make_project(name='short')  # default retention: 30 days
    long = make_project(owner=short.owner, name='long')
    Project.objects.filter(pk=long.pk).update(retention_days=90)
    old_short = make_event(make_endpoint(short), received_at=now - timedelta(days=31))
    fresh_short = make_event(make_endpoint(short), received_at=now - timedelta(days=1))
    old_long = make_event(make_endpoint(long), received_at=now - timedelta(days=40))
    DeliveryAttempt.objects.create(event=old_short, attempt_number=1, started_at=now, outcome='success')
    assert purge_old_events() >= 2
    assert set(Event.objects.values_list('id', flat=True)) == {fresh_short.id, old_long.id}
    assert DeliveryAttempt.objects.count() == 0  # attempts went with their event


@pytest.mark.django_db
def test_send_test_creates_a_queued_test_event(auth_client, make_project, make_endpoint, monkeypatch):
    woken = []
    monkeypatch.setattr('apps.events.views.enqueue_delivery', lambda event_id: woken.append(event_id))
    client = auth_client()
    endpoint = make_endpoint(make_project(owner=client.user))
    url = '/api/v1/endpoints/%s/send-test/' % endpoint.id
    response = client.post(url, {}, format='json')
    assert response.status_code == 202
    event = Event.objects.get()
    assert str(event.id) == response.json()['event_id']
    assert (event.run_trigger, event.event_type, event.status) == ('test', 'hookrelay.test', 'pending')
    assert woken == [event.pk]
    assert AuditLog.objects.filter(action='endpoint.test_sent').count() == 1
    assert auth_client().post(url, {}, format='json').status_code == 404  # someone else's endpoint
