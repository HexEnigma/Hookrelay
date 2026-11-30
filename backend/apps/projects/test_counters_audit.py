import json
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.audit.models import AuditLog


@pytest.mark.django_db
def test_project_list_reports_real_counts_even_with_several_endpoints(auth_client, make_project, make_endpoint, make_event):
    client = auth_client()
    project = make_project(owner=client.user)
    first, second = make_endpoint(project), make_endpoint(project, name='Second')
    make_event(first, status='failed')
    make_event(second, status='delivered')
    make_event(first, status='failed', received_at=timezone.now() - timedelta(days=2))
    row = client.get('/api/v1/projects/').json()['results'][0]
    assert (row['endpoint_count'], row['events_24h'], row['failed_24h']) == (2, 2, 1)


@pytest.mark.django_db
def test_changes_are_audited_newest_first_and_never_contain_secret_values(auth_client):
    client = auth_client()
    project = client.post('/api/v1/projects/', {'name': 'audited'}, format='json').json()
    endpoint = client.post('/api/v1/projects/%s/endpoints/' % project['id'], {
        'name': 'GitHub', 'provider': 'github', 'verification_mode': 'github',
        'inbound_secret': 'super-secret-value-123', 'destination_url': 'https://example.com/hook',
    }, format='json').json()
    client.patch('/api/v1/endpoints/%s/' % endpoint['id'], {'inbound_secret': 'another-secret-value-456', 'name': 'Renamed'}, format='json')
    client.post('/api/v1/endpoints/%s/rotate-secrets/' % endpoint['id'], {'which': 'outbound'}, format='json')
    client.patch('/api/v1/projects/%s/' % project['id'], {'retention_days': 45}, format='json')

    page = client.get('/api/v1/projects/%s/audit-log/' % project['id']).json()
    rows = page['results']
    assert [row['action'] for row in rows] == [
        'project.updated', 'endpoint.secret_rotated', 'endpoint.updated', 'endpoint.created', 'project.created',
    ]
    assert all(row['actor_email'] == client.user.email for row in rows)
    blob = json.dumps(rows)
    assert 'super-secret-value-123' not in blob and 'another-secret-value-456' not in blob and 'whsec_' not in blob
    updated = next(row for row in rows if row['action'] == 'endpoint.updated')
    assert updated['metadata']['fields'] == ['inbound_secret', 'name']  # names only, never values


@pytest.mark.django_db
def test_audit_log_pagination_isolation_and_deleted_projects(auth_client):
    client = auth_client()
    project = client.post('/api/v1/projects/', {'name': 'p'}, format='json').json()
    for days in (10, 20, 30, 40):
        client.patch('/api/v1/projects/%s/' % project['id'], {'retention_days': days}, format='json')
    url = '/api/v1/projects/%s/audit-log/' % project['id']
    first = client.get(url + '?limit=2').json()
    second = client.get(url + '?limit=2&cursor=' + first['next']).json()
    third = client.get(url + '?limit=2&cursor=' + second['next']).json()
    ids = [row['id'] for page in (first, second, third) for row in page['results']]
    assert len(ids) == 5 and len(set(ids)) == 5 and third['next'] is None
    assert auth_client().get(url).status_code == 404

    client.delete('/api/v1/projects/%s/' % project['id'])
    deleted = AuditLog.objects.get(action='project.deleted')
    assert deleted.project is None and deleted.target_id == project['id'] and deleted.metadata == {'name': 'p'}
