import hashlib
import hmac
import json
import time

import pytest

from apps.core.crypto import encrypt
from apps.events.models import Event


def digest(secret, payload):
    return hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()


def github_headers(body, delivery='d-1', secret='gh-secret'):
    return {
        'HTTP_X_HUB_SIGNATURE_256': 'sha256=' + digest(secret, body),
        'HTTP_X_GITHUB_EVENT': 'push',
        'HTTP_X_GITHUB_DELIVERY': delivery,
    }


def post(client, endpoint, body, **headers):
    return client.post('/hooks/' + endpoint.receive_token + '/', data=body, content_type='application/json', **headers)


@pytest.fixture
def enqueued(monkeypatch):
    calls = []
    monkeypatch.setattr('apps.ingestion.views.enqueue_delivery', lambda event_id: calls.append(str(event_id)))
    return calls


@pytest.mark.django_db
def test_valid_github_event_is_stored_verified_and_queued(client, make_endpoint, enqueued):
    endpoint = make_endpoint()
    body = b'{"ref": "refs/heads/main", "zen": "Keep it logically awesome."}'
    response = post(
        client, endpoint, body, **github_headers(body),
        HTTP_AUTHORIZATION='Bearer leak-me', HTTP_X_API_KEY='leak-me-too',
    )
    assert response.status_code == 202
    event = Event.objects.get()
    assert response.json() == {'id': str(event.id), 'status': 'accepted'}
    assert bytes(event.body) == body  # the exact bytes, never re-serialised
    assert event.verification_status == 'verified' and event.status == 'pending'
    assert event.event_type == 'push' and event.source_event_id == 'd-1'
    assert event.body_size == len(body) and event.body_sha256 == hashlib.sha256(body).hexdigest()
    for forbidden in ('authorization', 'x-api-key', 'x-hub-signature-256'):
        assert forbidden not in event.headers
    assert event.headers['x-github-event'] == 'push'
    assert enqueued == [str(event.id)]


@pytest.mark.django_db
@pytest.mark.parametrize('headers', [
    {'HTTP_X_HUB_SIGNATURE_256': 'sha256=' + '0' * 64, 'HTTP_X_GITHUB_DELIVERY': 'd-9'},
    {'HTTP_X_GITHUB_DELIVERY': 'd-9'},
])
def test_invalid_or_missing_signature_is_rejected_and_the_payload_is_not_kept(client, make_endpoint, enqueued, headers):
    endpoint = make_endpoint()
    body = b'{"secret": "do-not-store-me"}'
    response = post(client, endpoint, body, **headers)
    assert response.status_code == 401
    assert response.json()['error']['code'] == 'invalid_signature'
    event = Event.objects.get()
    assert event.status == 'rejected' and event.verification_status == 'failed'
    assert bytes(event.body) == b'' and event.body_size == len(body) and event.body_sha256
    assert event.source_event_id is None
    assert enqueued == []


@pytest.mark.django_db
def test_endpoint_without_verification_marks_events_unverified(client, make_endpoint, enqueued):
    endpoint = make_endpoint(provider='generic', verification_mode='none', inbound_secret_enc='')
    response = post(client, endpoint, b'{"a": 1}')
    assert response.status_code == 202
    assert Event.objects.get().verification_status == 'unverified'
    assert len(enqueued) == 1


@pytest.mark.django_db
def test_generic_hmac_with_timestamp_and_event_id(client, make_endpoint, enqueued):
    endpoint = make_endpoint(provider='generic', verification_mode='generic_hmac', inbound_secret_enc=encrypt('k'))
    body = b'{"order": 7}'
    stamp = str(int(time.time()))
    good = {
        'HTTP_X_SIGNATURE': 'sha256=' + digest('k', stamp.encode() + b'.' + body),
        'HTTP_X_TIMESTAMP': stamp,
        'HTTP_X_EVENT_ID': 'order-7',
        'HTTP_X_EVENT_TYPE': 'order.created',
    }
    assert post(client, endpoint, body, **good).status_code == 202
    event = Event.objects.get()
    assert event.source_event_id == 'order-7' and event.event_type == 'order.created'
    stale = str(int(time.time()) - 1000)
    old = {**good, 'HTTP_X_TIMESTAMP': stale, 'HTTP_X_SIGNATURE': 'sha256=' + digest('k', stale.encode() + b'.' + body), 'HTTP_X_EVENT_ID': 'order-8'}
    assert post(client, endpoint, body, **old).status_code == 401


@pytest.mark.django_db
def test_stripe_event_reads_id_and_type_from_the_body(client, make_endpoint, enqueued):
    endpoint = make_endpoint(provider='stripe', verification_mode='stripe', inbound_secret_enc=encrypt('whsec_x'))
    body = json.dumps({'id': 'evt_123', 'type': 'payment_intent.succeeded'}).encode()
    stamp = int(time.time())
    header = 't=%d,v1=%s' % (stamp, digest('whsec_x', str(stamp).encode() + b'.' + body))
    assert post(client, endpoint, body, HTTP_STRIPE_SIGNATURE=header).status_code == 202
    event = Event.objects.get()
    assert event.source_event_id == 'evt_123' and event.event_type == 'payment_intent.succeeded'
    old_header = 't=%d,v1=%s' % (stamp - 1000, digest('whsec_x', str(stamp - 1000).encode() + b'.' + body))
    assert post(client, endpoint, body, HTTP_STRIPE_SIGNATURE=old_header).status_code == 401


@pytest.mark.django_db
def test_duplicate_delivery_is_acknowledged_once_and_stored_once(client, make_endpoint, enqueued):
    endpoint = make_endpoint()
    body = b'{"ref": "refs/heads/main"}'
    first = post(client, endpoint, body, **github_headers(body, delivery='same-id'))
    second = post(client, endpoint, body, **github_headers(body, delivery='same-id'))
    assert first.status_code == 202 and second.status_code == 200
    assert second.json() == {'id': first.json()['id'], 'status': 'duplicate'}
    assert Event.objects.count() == 1 and len(enqueued) == 1


@pytest.mark.django_db
def test_request_validation_errors(client, make_endpoint, settings, enqueued):
    endpoint = make_endpoint(provider='generic', verification_mode='none', inbound_secret_enc='')
    settings.MAX_BODY_BYTES = 100
    big = post(client, endpoint, b'x' * 200)
    assert big.status_code == 413 and big.json()['error']['code'] == 'payload_too_large'
    assert post(client, endpoint, b'').status_code == 400
    assert client.get('/hooks/' + endpoint.receive_token + '/').status_code == 405
    missing = client.post('/hooks/not-a-real-token/', data=b'{}', content_type='application/json')
    assert missing.status_code == 404 and missing.json()['error']['code'] == 'not_found'
    assert Event.objects.count() == 0


@pytest.mark.django_db
def test_inactive_endpoint_answers_410(client, make_endpoint, enqueued):
    endpoint = make_endpoint(is_active=False)
    response = post(client, endpoint, b'{}')
    assert response.status_code == 410 and response.json()['error']['code'] == 'endpoint_inactive'


@pytest.mark.django_db
def test_rate_limit_per_endpoint(client, make_endpoint, settings, enqueued):
    settings.INGEST_RATE_PER_ENDPOINT = 3
    endpoint = make_endpoint(provider='generic', verification_mode='none', inbound_secret_enc='')
    codes = [post(client, endpoint, b'{"n": %d}' % n).status_code for n in range(4)]
    assert codes == [202, 202, 202, 429]
