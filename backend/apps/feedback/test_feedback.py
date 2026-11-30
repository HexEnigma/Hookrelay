import pytest

from apps.feedback.models import FeedbackEntry

URL = '/api/v1/feedback/'


@pytest.mark.django_db
def test_rating_or_message_is_stored_for_the_signed_in_user(auth_client):
    client = auth_client()
    rated = client.post(URL, {'context': 'diagnosis', 'rating': 4}, format='json')
    wrote = client.post(URL, {'context': 'events/detail', 'message': 'The setup step was confusing.'}, format='json')
    assert rated.status_code == wrote.status_code == 201 and set(rated.json()) == {'id'}
    assert FeedbackEntry.objects.filter(user=client.user).count() == 2


@pytest.mark.django_db
@pytest.mark.parametrize('body', [{}, {'context': 'x'}, {'rating': 6}, {'rating': 0, 'message': ''}, {'message': 'x' * 2001}])
def test_invalid_feedback_is_rejected(auth_client, body):
    response = auth_client().post(URL, body, format='json')
    assert response.status_code == 400 and response.json()['error']['code'] == 'validation_error'


@pytest.mark.django_db
def test_feedback_requires_login(client):
    assert client.post(URL, {'rating': 5}, content_type='application/json').status_code == 401
