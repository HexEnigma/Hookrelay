import pytest

from apps.projects.test_projects_api import make_endpoint, make_project


@pytest.mark.django_db
@pytest.mark.parametrize('name, value', [
    ('Bad Name', 'x'),
    ('Host', 'x'),
    ('Content-Type', 'x'),
    ('X-HookRelay-Signature', 'x'),
    ('X-Api-Key', 'line\r\nInjected: yes'),
])
def test_unsafe_destination_headers_are_rejected(auth_client, name, value):
    client = auth_client()
    project_id = make_project(client).json()['id']
    response = make_endpoint(client, project_id, destination_header_name=name, destination_header_value=value)
    assert response.status_code == 400


@pytest.mark.django_db
def test_ordinary_destination_header_is_accepted(auth_client):
    client = auth_client()
    project_id = make_project(client).json()['id']
    response = make_endpoint(client, project_id, destination_header_name='Authorization', destination_header_value='Bearer abc')
    assert response.status_code == 201
