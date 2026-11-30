import json

import httpx
import pytest

from apps.diagnosis.models import AIDiagnosis
from apps.diagnosis.service import run

URL = 'http://llm.local:11434/v1/chat/completions'
RULES_SUMMARY = 'The destination answered with a server error (HTTP 5xx).'


@pytest.fixture
def llm(settings, monkeypatch):
    settings.AI_PROVIDER = 'openai_compatible'
    settings.AI_BASE_URL = 'http://llm.local:11434/v1'
    settings.AI_MODEL = 'test-model'
    settings.AI_API_KEY = 'key-123'
    monkeypatch.setattr('apps.diagnosis.providers.RETRY_DELAY_SECONDS', 0)


def model_answer(**overrides):
    data = {
        'summary': 'Every attempt got a server error.',
        'likely_cause': 'Your application is failing or unavailable.',
        'evidence': [{'attempt_number': 1, 'detail': 'Attempt 1: HTTP 503'}],
        'recommended_steps': ['Check your application logs.', 'Replay the event after the fix.'],
        'failure_nature': 'temporary',
        'confidence': 'medium',
        'caveats': 'Based on two attempts only.',
    }
    data.update(overrides)
    return data


def reply(content, **extra):
    return {'choices': [{'message': {'content': content}}], **extra}


def pending(event):
    return AIDiagnosis.objects.create(event=event, fingerprint='f' * 64)


@pytest.mark.django_db
def test_valid_model_answer_is_stored_as_llm(llm, make_failed_event, respx_mock):
    event = make_failed_event()
    route = respx_mock.post(URL).respond(200, json=reply(json.dumps(model_answer()), usage={'prompt_tokens': 321, 'completion_tokens': 123}))
    diagnosis = run(pending(event))
    assert (diagnosis.status, diagnosis.source, diagnosis.model) == ('ready', 'llm', 'test-model')
    assert (diagnosis.input_tokens, diagnosis.output_tokens) == (321, 123)
    assert diagnosis.result['summary'] == 'Every attempt got a server error.'
    assert diagnosis.failure_class == 'http_5xx' and diagnosis.input_chars > 0

    request = route.calls.last.request
    assert request.headers['authorization'] == 'Bearer key-123'
    sent = json.loads(request.content)
    assert sent['messages'][0]['role'] == 'system' and 'untrusted_data' in sent['messages'][0]['content']
    user_part = json.loads(sent['messages'][1]['content'])
    assert set(user_part) == {'facts', 'untrusted_data'}
    assert 'refs/heads/main' not in request.content.decode()  # the webhook body never leaves the server


@pytest.mark.django_db
def test_code_fenced_json_is_accepted(llm, make_failed_event, respx_mock):
    respx_mock.post(URL).respond(200, json=reply('```json\n' + json.dumps(model_answer()) + '\n```'))
    assert run(pending(make_failed_event())).source == 'llm'


@pytest.mark.django_db
@pytest.mark.parametrize('content', [
    json.dumps(model_answer(summary='Fix it at https://evil.example/now')),  # injected link
    json.dumps(model_answer(evidence=[{'attempt_number': 7, 'detail': 'invented attempt'}])),
    json.dumps(model_answer(confidence='certain')),
    'Sorry, I cannot help with that.',  # not JSON at all
    '{"summary": ',  # truncated JSON
])
def test_bad_model_output_is_discarded_and_replaced_by_the_rules(llm, make_failed_event, respx_mock, content):
    respx_mock.post(URL).respond(200, json=reply(content))
    diagnosis = run(pending(make_failed_event()))
    assert (diagnosis.status, diagnosis.source) == ('ready', 'rules_fallback')
    assert diagnosis.result['summary'] == RULES_SUMMARY
    assert diagnosis.error_message


@pytest.mark.django_db
def test_provider_rate_limit_is_retried_once_then_falls_back(llm, make_failed_event, respx_mock):
    route = respx_mock.post(URL).respond(429)
    diagnosis = run(pending(make_failed_event()))
    assert route.call_count == 2
    assert (diagnosis.status, diagnosis.source) == ('ready', 'rules_fallback')


@pytest.mark.django_db
def test_unreachable_provider_falls_back(llm, make_failed_event, respx_mock):
    def down(request):
        raise httpx.ConnectError('refused', request=request)

    respx_mock.post(URL).mock(side_effect=down)
    diagnosis = run(pending(make_failed_event()))
    assert (diagnosis.status, diagnosis.source) == ('ready', 'rules_fallback')
    assert 'could not be reached' in diagnosis.error_message


@pytest.mark.django_db
def test_mock_mode_makes_no_network_call_at_all(make_failed_event, respx_mock):
    diagnosis = run(pending(make_failed_event()))  # respx_mock has no routes: any request would fail the test
    assert (diagnosis.source, diagnosis.provider) == ('rules_fallback', 'rules')
    assert diagnosis.result['recommended_steps']
