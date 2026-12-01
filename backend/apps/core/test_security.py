import hashlib
import hmac

import pytest
from django.test import RequestFactory
from rest_framework.test import APIClient

from apps.core.views import json_server_error
from apps.projects.models import Endpoint, Project

SAMPLE = '00000000-0000-0000-0000-000000000001'
PRIVATE = [
    ('get', '/api/v1/auth/me/'), ('patch', '/api/v1/auth/me/'), ('post', '/api/v1/auth/change-password/'),
    ('get', '/api/v1/projects/'), ('post', '/api/v1/projects/'),
    ('get', '/api/v1/projects/{id}/'), ('patch', '/api/v1/projects/{id}/'), ('delete', '/api/v1/projects/{id}/'),
    ('get', '/api/v1/projects/{id}/endpoints/'), ('post', '/api/v1/projects/{id}/endpoints/'),
    ('get', '/api/v1/endpoints/{id}/'), ('patch', '/api/v1/endpoints/{id}/'), ('delete', '/api/v1/endpoints/{id}/'),
    ('post', '/api/v1/endpoints/{id}/rotate-secrets/'), ('post', '/api/v1/endpoints/{id}/send-test/'),
    ('get', '/api/v1/projects/{id}/events/'), ('get', '/api/v1/events/{id}/'), ('get', '/api/v1/events/{id}/attempts/'),
    ('post', '/api/v1/events/{id}/replay/'), ('get', '/api/v1/projects/{id}/dashboard/summary/'),
    ('get', '/api/v1/projects/{id}/dashboard/timeseries/'), ('get', '/api/v1/projects/{id}/audit-log/'),
    ('get', '/api/v1/events/{id}/diagnosis/'), ('post', '/api/v1/events/{id}/diagnosis/'),
    ('post', '/api/v1/feedback/'),
]


@pytest.mark.django_db
@pytest.mark.parametrize('method, path', [(m, p.format(id=SAMPLE)) for m, p in PRIVATE])
def test_every_private_route_demands_a_token(method, path):
    client = APIClient()
    if method in ('post', 'patch'):
        response = getattr(client, method)(path, {}, format='json')
    else:
        response = getattr(client, method)(path)
    assert response.status_code == 401
    assert response.json()['error']['code'] == 'unauthenticated'


@pytest.mark.django_db
def test_security_headers_and_json_errors(client):
    response = client.get('/api/v1/health/')
    assert "default-src 'self'" in response['Content-Security-Policy']
    assert response['X-Frame-Options'] == 'DENY'
    assert response['X-Content-Type-Options'] == 'nosniff'
    assert response['Referrer-Policy'] == 'same-origin'
    missing = client.get('/api/v1/nope/')
    assert missing.status_code == 404 and missing.json()['error']['code'] == 'not_found'
    assert client.get('/nope/').status_code == 404  # non-API paths are not forced into JSON
    broken = json_server_error(RequestFactory().get('/api/v1/x/'))
    assert broken.status_code == 500 and b'server_error' in broken.content


@pytest.mark.django_db
def test_login_is_throttled(client):
    api = APIClient()
    codes = [api.post('/api/v1/auth/login/', {'email': 'x@example.com', 'password': 'wrong-password'}, format='json').status_code for _ in range(11)]
    assert codes[:10] == [401] * 10 and codes[10] == 429


@pytest.mark.django_db
def test_no_response_ever_contains_a_stored_secret(auth_client, client, monkeypatch):
    monkeypatch.setattr('apps.ingestion.views.enqueue_delivery', lambda event_id: None)
    api = auth_client()
    project = api.post('/api/v1/projects/', {'name': 'leaks'}, format='json').json()
    created = api.post('/api/v1/projects/%s/endpoints/' % project['id'], {
        'name': 'GitHub', 'provider': 'github', 'verification_mode': 'github',
        'inbound_secret': 'inbound-secret-AAA', 'destination_url': 'https://example.com/hook',
        'destination_header_name': 'Authorization', 'destination_header_value': 'Bearer header-secret-BBB',
    }, format='json').json()
    first_outbound = created['secrets']['outbound_signing_secret']
    body = b'{"zen": "ok"}'
    signature = 'sha256=' + hmac.new(b'inbound-secret-AAA', body, hashlib.sha256).hexdigest()
    token = created['receive_url'].rstrip('/').rsplit('/', 1)[1]
    sent = client.post(
        '/hooks/%s/' % token, data=body, content_type='application/json',
        HTTP_X_HUB_SIGNATURE_256=signature, HTTP_X_GITHUB_DELIVERY='leak-1',
    )
    assert sent.status_code == 202
    event_id = sent.json()['id']
    rotated = api.post('/api/v1/endpoints/%s/rotate-secrets/' % created['id'], {'which': 'outbound'}, format='json').json()['secret']
    urls = [
        '/api/v1/projects/', '/api/v1/projects/%s/' % project['id'],
        '/api/v1/projects/%s/endpoints/' % project['id'], '/api/v1/endpoints/%s/' % created['id'],
        '/api/v1/projects/%s/events/' % project['id'], '/api/v1/events/%s/' % event_id,
        '/api/v1/events/%s/attempts/' % event_id, '/api/v1/projects/%s/dashboard/summary/' % project['id'],
        '/api/v1/projects/%s/audit-log/' % project['id'], '/api/v1/auth/me/',
    ]
    for url in urls:
        text = api.get(url).content.decode()
        for forbidden in ('inbound-secret-AAA', 'header-secret-BBB', first_outbound, rotated, 'gAAAA'):  # gAAAA = Fernet token prefix
            assert forbidden not in text, (url, forbidden)


@pytest.mark.django_db
def test_read_only_and_foreign_fields_cannot_be_written(auth_client, make_project):
    api = auth_client()
    foreign = make_project()
    project = api.post('/api/v1/projects/', {'name': 'mine'}, format='json').json()
    api.patch('/api/v1/projects/%s/' % project['id'], {'owner': str(foreign.owner_id), 'id': str(foreign.id), 'name': 'renamed'}, format='json')
    mine = Project.objects.get(pk=project['id'])
    assert mine.owner == api.user and mine.name == 'renamed'

    endpoint = api.post('/api/v1/projects/%s/endpoints/' % project['id'], {
        'name': 'e', 'provider': 'generic', 'verification_mode': 'none', 'destination_url': 'https://example.com/h',
    }, format='json').json()
    before = Endpoint.objects.get(pk=endpoint['id']).receive_token
    api.patch('/api/v1/endpoints/%s/' % endpoint['id'], {
        'receive_token': 'hacked', 'project': str(foreign.id), 'project_id': str(foreign.id), 'is_active': False,
    }, format='json')
    after = Endpoint.objects.get(pk=endpoint['id'])
    assert after.receive_token == before and str(after.project_id) == project['id'] and after.is_active is False


@pytest.mark.django_db
def test_filters_cannot_reach_another_users_events(auth_client, make_project, make_endpoint, make_event):
    api = auth_client()
    mine = make_project(owner=api.user)
    foreign_endpoint = make_endpoint(make_project())
    make_event(foreign_endpoint)
    result = api.get('/api/v1/projects/%s/events/?endpoint=%s' % (mine.id, foreign_endpoint.id))
    assert result.status_code == 200 and result.json()['results'] == []
