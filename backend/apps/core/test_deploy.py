import pytest
from django.test import RequestFactory

from apps.core.network import client_ip


def test_forwarded_header_is_trusted_only_as_far_as_our_proxy_count(settings):
    request = RequestFactory().get('/', HTTP_X_FORWARDED_FOR='1.1.1.1, 9.9.9.9', REMOTE_ADDR='10.0.0.2')
    settings.TRUSTED_PROXY_COUNT = 0
    assert client_ip(request) == '10.0.0.2'
    settings.TRUSTED_PROXY_COUNT = 1
    assert client_ip(request) == '9.9.9.9'  # the entry our proxy wrote; the spoofed first entry is ignored
    settings.TRUSTED_PROXY_COUNT = 2
    assert client_ip(request) == '1.1.1.1'
    assert client_ip(RequestFactory().get('/', REMOTE_ADDR='10.0.0.2')) == '10.0.0.2'


def test_deep_links_load_the_built_app_but_api_paths_do_not(client, settings, tmp_path):
    index = tmp_path / 'index.html'
    index.write_text('<html><div id="root"></div></html>')
    settings.SPA_INDEX = index
    for path in ('/', '/login', '/app/projects/abc/events'):
        response = client.get(path)
        assert response.status_code == 200 and b'id="root"' in b''.join(response.streaming_content)
    missing = client.get('/api/v1/nope/')
    assert missing.status_code == 404 and missing.json()['error']['code'] == 'not_found'
    settings.SPA_INDEX = tmp_path / 'absent.html'
    assert client.get('/login').status_code == 404


def test_demo_sink_is_off_by_default(client):
    assert client.post('/demo-sink/ok/', data=b'{}', content_type='application/json').status_code == 404


def test_demo_sink_behaviours(client, settings):
    settings.DEMO_SINK_ENABLED = True
    post = lambda path, **headers: client.post(path, data=b'{"a": 1}', content_type='application/json', **headers)  # noqa: E731
    assert post('/demo-sink/ok/').status_code == 200
    assert post('/demo-sink/always-fails/').status_code == 503
    assert post('/demo-sink/unauthorized/').status_code == 401
    assert client.get('/demo-sink/ok/').status_code == 405
    assert post('/demo-sink/flaky/', HTTP_X_HOOKRELAY_EVENT_ID='evt-1').status_code == 503  # first delivery fails
    assert post('/demo-sink/flaky/', HTTP_X_HOOKRELAY_EVENT_ID='evt-1').status_code == 200  # the retry works
    assert post('/demo-sink/flaky/', HTTP_X_HOOKRELAY_EVENT_ID='evt-2').status_code == 503  # a new event fails once
