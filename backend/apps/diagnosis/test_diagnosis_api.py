from datetime import timedelta

import pytest
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.diagnosis.models import AIDiagnosis
from apps.diagnosis.tasks import run_diagnosis
from apps.events.models import DeliveryAttempt


@pytest.fixture
def owned(auth_client, make_project, make_endpoint, make_failed_event):
    client = auth_client()
    endpoint = make_endpoint(make_project(owner=client.user))
    return client, endpoint, make_failed_event(endpoint)


@pytest.fixture
def queued(monkeypatch):
    calls = []
    monkeypatch.setattr('apps.diagnosis.views.enqueue_diagnosis', lambda diagnosis_id: calls.append(str(diagnosis_id)))
    return calls


def url(event):
    return '/api/v1/events/%s/diagnosis/' % event.id


@pytest.mark.django_db
def test_only_failed_events_can_be_diagnosed(owned, make_event, queued):
    client, endpoint, _ = owned
    delivered = make_event(endpoint, status='delivered', next_attempt_at=None)
    assert client.post(url(delivered), {}, format='json').status_code == 409
    assert queued == []


@pytest.mark.django_db
def test_request_queue_complete_then_serve_from_cache(owned, queued):
    client, endpoint, event = owned
    assert client.get(url(event)).status_code == 404  # nothing requested yet
    first = client.post(url(event), {}, format='json')
    assert first.status_code == 202 and first.json()['status'] == 'pending' and first.json()['result'] is None
    assert queued == [first.json()['id']]
    assert AuditLog.objects.filter(action='event.diagnosis_requested').count() == 1

    assert client.get(url(event)).json()['status'] == 'pending'
    run_diagnosis(first.json()['id'])  # what the worker does
    ready = client.get(url(event)).json()
    assert ready['status'] == 'ready' and ready['source'] == 'rules_fallback' and ready['stale'] is False
    assert ready['result']['recommended_steps'] and ready['failure_class'] == 'http_5xx'

    again = client.post(url(event), {}, format='json')  # same failure facts: cached, no new work
    assert again.status_code == 200 and again.json()['id'] == first.json()['id']
    assert queued == [first.json()['id']] and AIDiagnosis.objects.count() == 1


@pytest.mark.django_db
def test_new_attempts_make_the_diagnosis_stale_and_allow_a_new_one(owned, queued):
    client, endpoint, event = owned
    first = client.post(url(event), {}, format='json').json()
    run_diagnosis(first['id'])
    DeliveryAttempt.objects.create(
        event=event, attempt_number=3, started_at=timezone.now(), outcome='timeout', error_message='No response within 15 s.',
    )
    assert client.get(url(event)).json()['stale'] is True
    second = client.post(url(event), {}, format='json')
    assert second.status_code == 202 and second.json()['id'] != first['id']
    assert AIDiagnosis.objects.count() == 2


@pytest.mark.django_db
def test_daily_quota_limits_new_diagnoses_but_not_cached_ones(owned, make_failed_event, settings, queued):
    client, endpoint, event = owned
    settings.AI_DAILY_QUOTA = 1
    assert client.post(url(event), {}, format='json').status_code == 202
    other = make_failed_event(endpoint)
    refused = client.post(url(other), {}, format='json')
    assert refused.status_code == 429 and refused.json()['error']['code'] == 'rate_limited'
    assert client.post(url(event), {}, format='json').status_code == 202  # the stored, still-pending one


@pytest.mark.django_db
def test_a_diagnosis_nobody_picked_up_times_out_and_can_be_retried(owned, queued):
    client, endpoint, event = owned
    first = client.post(url(event), {}, format='json').json()
    AIDiagnosis.objects.update(created_at=timezone.now() - timedelta(minutes=5))
    assert client.get(url(event)).json()['status'] == 'error'
    retry = client.post(url(event), {}, format='json')
    assert retry.status_code == 202 and retry.json()['id'] == first['id'] and retry.json()['status'] == 'pending'
    assert len(queued) == 2


@pytest.mark.django_db
def test_other_users_get_404(owned, auth_client, queued):
    _, _, event = owned
    intruder = auth_client()
    assert intruder.get(url(event)).status_code == 404
    assert intruder.post(url(event), {}, format='json').status_code == 404
    assert queued == [] and AIDiagnosis.objects.count() == 0
