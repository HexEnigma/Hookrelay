import pytest
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_health_reports_ok():
    response = APIClient().get('/api/v1/health/')
    assert response.status_code == 200
    body = response.json()
    assert body['status'] == 'ok'
    assert body['database'] == 'ok'
