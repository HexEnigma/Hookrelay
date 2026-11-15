import pytest
from django.conf import settings
from rest_framework.test import APIClient

REGISTER = '/api/v1/auth/register/'
LOGIN = '/api/v1/auth/login/'
REFRESH = '/api/v1/auth/refresh/'
LOGOUT = '/api/v1/auth/logout/'
ME = '/api/v1/auth/me/'
CHANGE = '/api/v1/auth/change-password/'
CSRF = {'HTTP_X_REQUESTED_WITH': 'HookRelay'}
PASSWORD = 'a-long-password-123'


def register(client, email='new@example.com', password=PASSWORD):
    return client.post(
        REGISTER, {'email': email, 'password': password, 'display_name': 'New'}, format='json'
    )


@pytest.mark.django_db
def test_register_returns_user_access_token_and_httponly_cookie():
    client = APIClient()
    response = register(client)
    assert response.status_code == 201
    body = response.json()
    assert body['user']['email'] == 'new@example.com'
    assert 'password' not in body['user']
    assert body['access']
    cookie = response.cookies[settings.REFRESH_COOKIE_NAME]
    assert cookie['httponly']
    assert cookie['samesite'] == 'Lax'


@pytest.mark.django_db
def test_register_duplicate_email_is_a_conflict_regardless_of_case():
    register(APIClient(), email='dup@example.com')
    response = register(APIClient(), email='DUP@example.com')
    assert response.status_code == 409
    assert response.json()['error']['code'] == 'conflict'


@pytest.mark.django_db
def test_register_rejects_weak_password_with_field_errors():
    response = register(APIClient(), password='short')
    assert response.status_code == 400
    error = response.json()['error']
    assert error['code'] == 'validation_error'
    assert 'password' in error['fields']


@pytest.mark.django_db
def test_login_success_and_identical_failure_messages(make_user):
    make_user(email='login@example.com')
    ok = APIClient().post(LOGIN, {'email': 'login@example.com', 'password': PASSWORD}, format='json')
    assert ok.status_code == 200 and ok.json()['access']
    wrong = APIClient().post(LOGIN, {'email': 'login@example.com', 'password': 'nope-nope-nope'}, format='json')
    unknown = APIClient().post(LOGIN, {'email': 'ghost@example.com', 'password': PASSWORD}, format='json')
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()['error']['message'] == unknown.json()['error']['message']


@pytest.mark.django_db
def test_refresh_rotates_token_and_old_token_is_rejected():
    client = APIClient()
    register(client)
    old = client.cookies[settings.REFRESH_COOKIE_NAME].value
    response = client.post(REFRESH, **CSRF)
    assert response.status_code == 200 and response.json()['access']
    assert client.cookies[settings.REFRESH_COOKIE_NAME].value != old
    client.cookies[settings.REFRESH_COOKIE_NAME] = old
    assert client.post(REFRESH, **CSRF).status_code == 401


@pytest.mark.django_db
def test_refresh_requires_the_csrf_header_and_a_cookie():
    client = APIClient()
    register(client)
    assert client.post(REFRESH).status_code == 403
    assert APIClient().post(REFRESH, **CSRF).status_code == 401


@pytest.mark.django_db
def test_logout_revokes_the_refresh_token():
    client = APIClient()
    register(client)
    old = client.cookies[settings.REFRESH_COOKIE_NAME].value
    assert client.post(LOGOUT, **CSRF).status_code == 204
    client.cookies[settings.REFRESH_COOKIE_NAME] = old
    assert client.post(REFRESH, **CSRF).status_code == 401


@pytest.mark.django_db
def test_me_requires_authentication_and_can_update_display_name(auth_client):
    assert APIClient().get(ME).status_code == 401
    client = auth_client()
    assert client.get(ME).json()['email'] == client.user.email
    updated = client.patch(ME, {'display_name': 'Renamed'}, format='json')
    assert updated.status_code == 200 and updated.json()['display_name'] == 'Renamed'


@pytest.mark.django_db
def test_change_password_validates_and_revokes_refresh_tokens(make_user):
    make_user(email='cp@example.com')
    client = APIClient()
    login = client.post(LOGIN, {'email': 'cp@example.com', 'password': PASSWORD}, format='json')
    old = client.cookies[settings.REFRESH_COOKIE_NAME].value
    client.credentials(HTTP_AUTHORIZATION='Bearer ' + login.json()['access'])
    wrong = client.post(CHANGE, {'current_password': 'bad-bad-bad', 'new_password': 'another-long-pass-456'}, format='json')
    assert wrong.status_code == 400
    ok = client.post(CHANGE, {'current_password': PASSWORD, 'new_password': 'another-long-pass-456'}, format='json')
    assert ok.status_code == 204
    client.cookies[settings.REFRESH_COOKIE_NAME] = old
    assert client.post(REFRESH, **CSRF).status_code == 401
