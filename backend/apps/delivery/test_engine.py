from datetime import timedelta

import httpx
import pytest
from django.utils import timezone

from apps.core.crypto import encrypt
from apps.delivery.engine import due_event_ids, run_delivery
from apps.delivery.signing import sign
from apps.events.models import Event

DEST = 'https://93.184.216.34/webhooks'


def seconds_until(moment):
    return (moment - timezone.now()).total_seconds()


@pytest.mark.django_db
def test_successful_delivery_forwards_exact_bytes_with_a_valid_signature(make_event, respx_mock):
    route = respx_mock.post(DEST).respond(200, json={'ok': True})
    event = make_event(body=b'{"b":1,  "a":2}')  # odd spacing proves nothing is re-serialised
    run_delivery(event.id)
    event.refresh_from_db()
    assert event.status == 'delivered' and event.attempt_count == 1 and event.run_attempts == 1
    assert event.delivered_at and event.next_attempt_at is None and event.locked_until is None
    attempt = event.attempts.get()
    assert (attempt.outcome, attempt.status_code, attempt.trigger) == ('success', 200, 'auto')
    assert attempt.resolved_ip == '93.184.216.34' and attempt.destination_host == 'example.com'
    request = route.calls.last.request
    assert request.content == b'{"b":1,  "a":2}'
    assert request.headers['host'] == 'example.com'
    assert request.headers['x-hookrelay-event-id'] == str(event.id)
    assert request.headers['x-hookrelay-attempt'] == '1'
    assert request.headers['x-hookrelay-signature'] == sign('whsec_test', request.headers['x-hookrelay-timestamp'], request.content)
    assert 'x-hookrelay-replay' not in request.headers
    assert request.headers['x-github-event'] == 'push'


@pytest.mark.django_db
def test_configured_destination_header_is_decrypted_and_sent(make_endpoint, make_event, respx_mock):
    endpoint = make_endpoint(
        destination_header_name='Authorization', destination_header_value_enc=encrypt('Bearer abc123')
    )
    route = respx_mock.post(DEST).respond(200)
    run_delivery(make_event(endpoint).id)
    assert route.calls.last.request.headers['authorization'] == 'Bearer abc123'


@pytest.mark.django_db
def test_server_error_schedules_a_retry_about_a_minute_later(make_event, respx_mock):
    respx_mock.post(DEST).respond(503, text='Service Unavailable')
    event = make_event()
    run_delivery(event.id)
    event.refresh_from_db()
    assert event.status == 'retrying' and event.run_attempts == 1 and event.locked_until is None
    assert 45 <= seconds_until(event.next_attempt_at) <= 72
    attempt = event.attempts.get()
    assert attempt.retryable is True and attempt.scheduled_retry_at == event.next_attempt_at


@pytest.mark.django_db
def test_event_fails_when_the_attempts_are_used_up(make_endpoint, make_event, respx_mock):
    respx_mock.post(DEST).respond(503)
    event = make_event(make_endpoint(max_attempts=2))
    run_delivery(event.id)
    Event.objects.filter(pk=event.pk).update(next_attempt_at=timezone.now() - timedelta(seconds=1))
    run_delivery(event.id)
    event.refresh_from_db()
    assert event.status == 'failed' and event.attempt_count == 2 and event.next_attempt_at is None
    assert [a.attempt_number for a in event.attempts.all()] == [1, 2]


@pytest.mark.django_db
@pytest.mark.parametrize('code', [400, 401, 403, 404, 410, 422])
def test_client_errors_fail_at_once_without_retry(make_event, respx_mock, code):
    respx_mock.post(DEST).respond(code, text='nope')
    event = make_event()
    run_delivery(event.id)
    event.refresh_from_db()
    assert event.status == 'failed' and event.next_attempt_at is None
    attempt = event.attempts.get()
    assert attempt.retryable is False and attempt.status_code == code


@pytest.mark.django_db
def test_redirects_are_not_followed(make_event, respx_mock):
    route = respx_mock.post(DEST).respond(301, headers={'Location': 'https://169.254.169.254/latest/meta-data'})
    event = make_event()
    run_delivery(event.id)
    event.refresh_from_db()
    assert route.call_count == 1 and event.status == 'failed'
    assert event.attempts.get().status_code == 301


@pytest.mark.django_db
@pytest.mark.parametrize('header, low, high', [('120', 115, 125), ('99999', 3595, 3605)])
def test_retry_after_is_honoured_and_capped_at_one_hour(make_event, respx_mock, header, low, high):
    respx_mock.post(DEST).respond(429, headers={'Retry-After': header})
    event = make_event()
    run_delivery(event.id)
    event.refresh_from_db()
    assert event.status == 'retrying' and low <= seconds_until(event.next_attempt_at) <= high


@pytest.mark.django_db
def test_timeouts_and_connection_errors_are_retryable_failures(make_event, respx_mock):
    def slow(request):
        raise httpx.ReadTimeout('slow', request=request)

    def refused(request):
        raise httpx.ConnectError('Connection refused', request=request)

    respx_mock.post(DEST).mock(side_effect=slow)
    timed_out = make_event()
    run_delivery(timed_out.id)
    attempt = timed_out.attempts.get()
    assert (attempt.outcome, attempt.retryable, attempt.status_code) == ('timeout', True, None)
    assert 'No response within 15 s' in attempt.error_message

    respx_mock.post(DEST).mock(side_effect=refused)
    refused_event = make_event()
    run_delivery(refused_event.id)
    attempt = refused_event.attempts.get()
    assert (attempt.outcome, attempt.error_message) == ('connection_error', 'Connection refused.')
    refused_event.refresh_from_db()
    assert refused_event.status == 'retrying'


@pytest.mark.django_db
def test_destination_resolving_to_a_private_address_is_blocked_at_send_time(make_endpoint, make_event, fake_dns, respx_mock):
    endpoint = make_endpoint(destination_url='https://shifty.example.com/hook')  # public when saved...
    fake_dns['shifty.example.com'] = ['10.0.0.1']  # ...private by the time we deliver (DNS rebinding)
    event = make_event(endpoint)
    run_delivery(event.id)  # respx_mock has no routes: any real request would fail the test
    event.refresh_from_db()
    attempt = event.attempts.get()
    assert (attempt.outcome, attempt.retryable, attempt.status_code) == ('blocked', False, None)
    assert event.status == 'failed'


@pytest.mark.django_db
def test_development_flag_skips_ip_pinning_for_local_destinations(make_endpoint, make_event, respx_mock, settings):
    settings.ALLOW_PRIVATE_DESTINATIONS = True
    endpoint = make_endpoint(destination_url='http://localhost:9000/hook')
    respx_mock.post('http://localhost:9000/hook').respond(200)
    event = make_event(endpoint)
    run_delivery(event.id)
    attempt = event.attempts.get()
    assert attempt.outcome == 'success' and attempt.resolved_ip is None


@pytest.mark.django_db
def test_a_second_run_for_the_same_event_does_nothing(make_event, respx_mock):
    route = respx_mock.post(DEST).respond(200)
    event = make_event()
    assert run_delivery(event.id) == event.pk
    assert run_delivery(event.id) is None
    assert route.call_count == 1 and event.attempts.count() == 1


@pytest.mark.django_db
def test_events_that_are_locked_or_not_yet_due_are_left_alone(make_event):
    working = make_event(status='in_progress', locked_until=timezone.now() + timedelta(seconds=60), next_attempt_at=None)
    waiting = make_event(status='retrying', next_attempt_at=timezone.now() + timedelta(minutes=5))
    assert run_delivery(working.id) is None
    assert run_delivery(waiting.id) is None
    assert working.attempts.count() == 0 and waiting.attempts.count() == 0


@pytest.mark.django_db
def test_event_abandoned_by_a_crashed_worker_is_reclaimed(make_event, respx_mock):
    respx_mock.post(DEST).respond(200)
    event = make_event(status='in_progress', locked_until=timezone.now() - timedelta(seconds=1), next_attempt_at=None)
    run_delivery(event.id)
    event.refresh_from_db()
    assert event.status == 'delivered'


@pytest.mark.django_db
def test_replay_run_is_marked_and_attempt_numbers_continue(make_event, respx_mock):
    route = respx_mock.post(DEST).respond(200)
    event = make_event(attempt_count=3, run_attempts=0, run_trigger='replay')
    run_delivery(event.id)
    event.refresh_from_db()
    attempt = event.attempts.get()
    assert attempt.attempt_number == 4 and attempt.trigger == 'replay'
    request = route.calls.last.request
    assert request.headers['x-hookrelay-replay'] == 'true' and request.headers['x-hookrelay-attempt'] == '4'
    assert event.attempt_count == 4 and event.run_attempts == 1


@pytest.mark.django_db
def test_response_snippets_are_redacted_before_they_are_stored(make_event, respx_mock):
    respx_mock.post(DEST).respond(500, text='error: Bearer abcdef1234567890 rejected for admin@example.com')
    event = make_event()
    run_delivery(event.id)
    snippet = event.attempts.get().response_snippet
    assert 'abcdef1234567890' not in snippet and 'admin@example.com' not in snippet
    assert 'error:' in snippet


@pytest.mark.django_db
def test_an_unexpected_error_is_recorded_as_an_attempt_instead_of_wedging_the_event(make_event, monkeypatch):
    def explode(*args, **kwargs):
        raise RuntimeError('boom')

    monkeypatch.setattr('apps.delivery.engine.send', explode)
    event = make_event()
    run_delivery(event.id)
    event.refresh_from_db()
    attempt = event.attempts.get()
    assert attempt.error_message == 'Internal error while delivering: RuntimeError'
    assert event.status == 'retrying' and event.locked_until is None


@pytest.mark.django_db
def test_due_events_are_found_including_abandoned_ones(make_event):
    now = timezone.now()
    pending = make_event(next_attempt_at=now - timedelta(seconds=5))
    retry_due = make_event(status='retrying', next_attempt_at=now - timedelta(seconds=5))
    abandoned = make_event(status='in_progress', locked_until=now - timedelta(seconds=1), next_attempt_at=None)
    make_event(status='retrying', next_attempt_at=now + timedelta(minutes=5))
    make_event(status='delivered', next_attempt_at=None)
    make_event(status='failed', next_attempt_at=None)
    make_event(status='in_progress', locked_until=now + timedelta(seconds=60), next_attempt_at=None)
    assert set(due_event_ids()) == {pending.id, retry_due.id, abandoned.id}
