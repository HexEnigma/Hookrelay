from datetime import timedelta

import pytest
from django.utils import timezone

from apps.events.models import DeliveryAttempt


@pytest.fixture
def owned(auth_client, make_project, make_endpoint):
    client = auth_client()
    project = make_project(owner=client.user)
    return client, project, make_endpoint(project)


def base(project):
    return '/api/v1/projects/%s/dashboard/' % project.id


@pytest.mark.django_db
def test_summary_counts_the_success_rate_and_the_newest_failures(owned, make_event):
    client, project, endpoint = owned
    now = timezone.now()
    delivered = [make_event(endpoint, status='delivered', next_attempt_at=None) for _ in range(3)]
    for index in range(7):
        make_event(endpoint, status='failed', next_attempt_at=None, received_at=now - timedelta(minutes=index))
    make_event(endpoint, status='retrying')
    make_event(endpoint, status='pending')
    make_event(endpoint, status='rejected', body=b'')
    make_event(endpoint, status='delivered', next_attempt_at=None, received_at=now - timedelta(days=3))
    for event, ms in zip(delivered[:2], (100, 300)):
        DeliveryAttempt.objects.create(event=event, attempt_number=1, started_at=now, outcome='success', status_code=200, duration_ms=ms)

    day = client.get(base(project) + 'summary/?range=24h').json()
    assert (day['total'], day['delivered'], day['failed'], day['retrying'], day['pending'], day['rejected']) == (13, 3, 7, 1, 1, 1)
    assert day['success_rate'] == pytest.approx(0.3)  # 3 / (3 + 7); rejected and queued are not outcomes
    assert day['avg_delivery_ms'] == 200
    assert len(day['recent_failed']) == 5
    times = [row['received_at'] for row in day['recent_failed']]
    assert times == sorted(times, reverse=True)
    week = client.get(base(project) + 'summary/?range=7d').json()
    assert week['delivered'] == 4 and week['total'] == 14


@pytest.mark.django_db
def test_summary_of_an_empty_project_has_no_rate(owned):
    client, project, _ = owned
    data = client.get(base(project) + 'summary/').json()
    assert data['range'] == '24h' and data['total'] == 0
    assert data['success_rate'] is None and data['avg_delivery_ms'] is None and data['recent_failed'] == []


@pytest.mark.django_db
def test_timeseries_fills_empty_buckets(owned, make_event):
    client, project, endpoint = owned
    now = timezone.now()
    make_event(endpoint, status='delivered', next_attempt_at=None)
    make_event(endpoint, status='delivered', next_attempt_at=None)
    make_event(endpoint, status='failed', next_attempt_at=None)
    make_event(endpoint, status='delivered', next_attempt_at=None, received_at=now - timedelta(hours=2))
    day = client.get(base(project) + 'timeseries/?range=24h').json()
    assert day['bucket'] == 'hour' and len(day['points']) == 24
    assert sum(point['received'] for point in day['points']) == 4
    assert day['points'][-1] == {**day['points'][-1], 'received': 3, 'delivered': 2, 'failed': 1}
    assert day['points'][-3]['received'] == 1 and day['points'][-2]['received'] == 0
    week = client.get(base(project) + 'timeseries/?range=7d').json()
    assert week['bucket'] == 'day' and len(week['points']) == 7
    assert sum(point['received'] for point in week['points']) == 4
    assert len(client.get(base(project) + 'timeseries/?range=30d').json()['points']) == 30


@pytest.mark.django_db
def test_dashboard_validation_and_isolation(owned, auth_client):
    client, project, _ = owned
    for name in ('summary', 'timeseries'):
        bad = client.get(base(project) + name + '/?range=99d')
        assert bad.status_code == 400 and bad.json()['error']['fields']['range']
        assert auth_client().get(base(project) + name + '/').status_code == 404
