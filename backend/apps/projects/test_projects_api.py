import pytest

from apps.core.crypto import decrypt
from apps.projects.models import Endpoint

PROJECTS = '/api/v1/projects/'


def make_project(client, name='my-shop'):
    return client.post(PROJECTS, {'name': name, 'description': 'Shop'}, format='json')


def make_endpoint(client, project_id, **overrides):
    payload = {
        'name': 'GitHub pushes',
        'provider': 'github',
        'verification_mode': 'github',
        'inbound_secret': 'my-github-secret',
        'destination_url': 'https://example.com/webhooks',
        'timeout_seconds': 15,
        'max_attempts': 6,
    }
    payload.update(overrides)
    return client.post(PROJECTS + str(project_id) + '/endpoints/', payload, format='json')


@pytest.mark.django_db
def test_project_crud(auth_client):
    client = auth_client()
    created = make_project(client)
    assert created.status_code == 201
    project_id = created.json()['id']
    assert created.json()['endpoint_count'] == 0
    assert client.get(PROJECTS).json()['results'][0]['id'] == project_id
    updated = client.patch(PROJECTS + project_id + '/', {'retention_days': 60}, format='json')
    assert updated.status_code == 200 and updated.json()['retention_days'] == 60
    assert client.delete(PROJECTS + project_id + '/').status_code == 204
    assert client.get(PROJECTS + project_id + '/').status_code == 404


@pytest.mark.django_db
def test_project_name_must_be_unique_per_owner_but_not_across_owners(auth_client):
    first, second = auth_client(), auth_client()
    assert make_project(first, 'shared-name').status_code == 201
    duplicate = make_project(first, 'Shared-Name')
    assert duplicate.status_code == 400 and 'name' in duplicate.json()['error']['fields']
    assert make_project(second, 'shared-name').status_code == 201


@pytest.mark.django_db
@pytest.mark.parametrize('days', [0, 91])
def test_retention_days_must_be_between_1_and_90(auth_client, days):
    response = auth_client().post(PROJECTS, {'name': 'x', 'retention_days': days}, format='json')
    assert response.status_code == 400


@pytest.mark.django_db
def test_endpoint_creation_reveals_secrets_once_and_stores_them_encrypted(auth_client):
    client = auth_client()
    project_id = make_project(client).json()['id']
    created = make_endpoint(client, project_id)
    assert created.status_code == 201
    body = created.json()
    token = Endpoint.objects.get(pk=body['id']).receive_token
    assert body['receive_url'].endswith('/hooks/' + token + '/')
    assert body['secrets']['outbound_signing_secret'].startswith('whsec_')
    assert 'inbound_secret' not in body['secrets']  # the user supplied it, so it is not echoed
    stored = Endpoint.objects.get(pk=body['id'])
    assert stored.inbound_secret_enc != 'my-github-secret'
    assert decrypt(stored.inbound_secret_enc) == 'my-github-secret'
    assert decrypt(stored.outbound_signing_secret_enc) == body['secrets']['outbound_signing_secret']
    fetched = client.get('/api/v1/endpoints/' + body['id'] + '/').json()
    assert 'secrets' not in fetched and 'inbound_secret' not in fetched
    assert fetched['has_inbound_secret'] is True


@pytest.mark.django_db
def test_generic_hmac_endpoint_generates_an_inbound_secret(auth_client):
    client = auth_client()
    project_id = make_project(client).json()['id']
    response = make_endpoint(
        client, project_id, provider='generic', verification_mode='generic_hmac', inbound_secret=''
    )
    assert response.status_code == 201
    assert len(response.json()['secrets']['inbound_secret']) >= 32


@pytest.mark.django_db
def test_endpoint_validation_rules(auth_client):
    client = auth_client()
    project_id = make_project(client).json()['id']
    missing_secret = make_endpoint(client, project_id, inbound_secret='')
    assert missing_secret.status_code == 400 and 'inbound_secret' in missing_secret.json()['error']['fields']
    wrong_mode = make_endpoint(client, project_id, verification_mode='stripe')
    assert wrong_mode.status_code == 400 and 'verification_mode' in wrong_mode.json()['error']['fields']
    half_header = make_endpoint(client, project_id, destination_header_name='Authorization')
    assert half_header.status_code == 400
    too_many = make_endpoint(client, project_id, max_attempts=11)
    assert too_many.status_code == 400


@pytest.mark.django_db
@pytest.mark.parametrize('url', ['http://example.com/hook', 'https://127.0.0.1/hook', 'https://10.0.0.1/hook'])
def test_endpoint_rejects_unsafe_destinations_at_save_time(auth_client, url):
    client = auth_client()
    project_id = make_project(client).json()['id']
    response = make_endpoint(client, project_id, destination_url=url)
    assert response.status_code == 400
    assert 'destination_url' in response.json()['error']['fields']


@pytest.mark.django_db
def test_changing_destination_to_a_private_address_is_rejected(auth_client):
    client = auth_client()
    project_id = make_project(client).json()['id']
    endpoint_id = make_endpoint(client, project_id).json()['id']
    response = client.patch(
        '/api/v1/endpoints/' + endpoint_id + '/', {'destination_url': 'https://192.168.0.5/x'}, format='json'
    )
    assert response.status_code == 400


@pytest.mark.django_db
def test_rotate_secrets(auth_client):
    client = auth_client()
    project_id = make_project(client).json()['id']
    created = make_endpoint(client, project_id).json()
    url = '/api/v1/endpoints/' + created['id'] + '/rotate-secrets/'
    rotated = client.post(url, {'which': 'outbound'}, format='json')
    assert rotated.status_code == 200
    assert rotated.json()['secret'] != created['secrets']['outbound_signing_secret']
    assert client.post(url, {'which': 'inbound'}, format='json').status_code == 400  # github mode
    assert client.post(url, {'which': 'bogus'}, format='json').status_code == 400


def _call(client, method, url, body=None):
    if method in ('get', 'delete'):
        return getattr(client, method)(url)
    return getattr(client, method)(url, body or {}, format='json')


@pytest.mark.django_db
def test_other_users_get_404_on_every_route(auth_client):
    owner, intruder = auth_client(), auth_client()
    project_id = make_project(owner, 'private').json()['id']
    endpoint_id = make_endpoint(owner, project_id).json()['id']
    endpoint_payload = {
        'name': 'x', 'provider': 'generic', 'verification_mode': 'none',
        'destination_url': 'https://example.com/x',
    }
    attempts = [
        ('get', PROJECTS + project_id + '/', None),
        ('patch', PROJECTS + project_id + '/', {'name': 'hijacked'}),
        ('delete', PROJECTS + project_id + '/', None),
        ('get', PROJECTS + project_id + '/endpoints/', None),
        ('post', PROJECTS + project_id + '/endpoints/', endpoint_payload),
        ('get', '/api/v1/endpoints/' + endpoint_id + '/', None),
        ('patch', '/api/v1/endpoints/' + endpoint_id + '/', {'name': 'hijacked'}),
        ('delete', '/api/v1/endpoints/' + endpoint_id + '/', None),
        ('post', '/api/v1/endpoints/' + endpoint_id + '/rotate-secrets/', {'which': 'outbound'}),
    ]
    for method, url, body in attempts:
        response = _call(intruder, method, url, body)
        assert response.status_code == 404, (method, url)
        assert response.json()['error']['code'] == 'not_found'
    assert intruder.get(PROJECTS).json()['results'] == []
    assert owner.get(PROJECTS + project_id + '/').status_code == 200  # nothing was changed or deleted


@pytest.mark.django_db
def test_endpoints_require_authentication(client):
    assert client.get(PROJECTS).status_code == 401
