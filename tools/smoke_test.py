"""Smoke test for a deployed HookRelay.

python smoke_test.py https://your-domain [--insecure] [--sink BASE_URL] [--with-retry]
  --sink   address the SERVER should deliver to (default: the same address; use http://web:8000 in the local rehearsal)
"""
import argparse
import sys
import time
import uuid

import httpx

parser = argparse.ArgumentParser()
parser.add_argument('base')
parser.add_argument('--insecure', action='store_true')
parser.add_argument('--sink', default=None)
parser.add_argument('--with-retry', action='store_true')
args = parser.parse_args()

base = args.base.rstrip('/')
sink = (args.sink or base).rstrip('/')
client = httpx.Client(base_url=base, timeout=30, verify=not args.insecure)
headers = {}
failures = []


def check(name, ok, detail=''):
    print(('PASS  ' if ok else 'FAIL  ') + name + ('' if ok or not detail else '   -> ' + str(detail)[:300]))
    if not ok:
        failures.append(name)
    return ok


def api(method, path, **kwargs):
    return client.request(method, '/api/v1' + path, headers=headers, **kwargs)


def make_endpoint(project_id, name, path, attempts=3):
    response = api('POST', '/projects/%s/endpoints/' % project_id, json={
        'name': name, 'provider': 'generic', 'verification_mode': 'none',
        'destination_url': sink + path, 'max_attempts': attempts,
    })
    return response.json() if response.status_code == 201 else {'error': response.text}


def wait_for(event_id, statuses, seconds):
    deadline, event = time.time() + seconds, {}
    while time.time() < deadline:
        event = api('GET', '/events/%s/' % event_id).json()
        if event.get('status') in statuses:
            return event
        time.sleep(2)
    return event


response = client.get('/api/v1/health/')
check('health endpoint reports the database ok', response.status_code == 200 and response.json().get('database') == 'ok', response.text)
response = client.get('/')
check('the web app is served', response.status_code == 200 and 'id="root"' in response.text, response.status_code)
check('security headers are present', 'content-security-policy' in response.headers and response.headers.get('x-frame-options') == 'DENY')

email, password = 'smoke-%s@example.com' % uuid.uuid4().hex[:8], 'Smoke-test-' + uuid.uuid4().hex
response = client.post('/api/v1/auth/register/', json={'email': email, 'password': password, 'display_name': 'Smoke'})
if not check('register', response.status_code == 201, response.text):
    sys.exit(1)
headers['Authorization'] = 'Bearer ' + response.json()['access']
cookie = response.headers.get('set-cookie', '')
check('the refresh cookie is httpOnly' + (' and secure' if base.startswith('https') else ''), 'HttpOnly' in cookie and ('Secure' in cookie or not base.startswith('https')), cookie)
response = client.post('/api/v1/auth/refresh/', headers={'X-Requested-With': 'HookRelay'})
check('the session refreshes from the cookie', response.status_code == 200, response.text)

project = api('POST', '/projects/', json={'name': 'smoke'}).json()
ok_endpoint = make_endpoint(project['id'], 'demo ok', '/demo-sink/ok/')
if not check('create an endpoint (destination passes the SSRF check)', 'id' in ok_endpoint, ok_endpoint):
    sys.exit(1)

response = api('POST', '/endpoints/%s/send-test/' % ok_endpoint['id'])
check('send-test is accepted', response.status_code == 202, response.text)
event = wait_for(response.json().get('event_id'), {'delivered', 'failed'}, 60)
check('the test event is delivered by the worker', event.get('status') == 'delivered' and event.get('attempts'), event.get('status'))

hook = '/hooks/' + ok_endpoint['receive_url'].rstrip('/').rsplit('/', 1)[1] + '/'
first = client.post(hook, content=b'{"smoke": true}', headers={'Content-Type': 'application/json', 'X-Event-Id': 'smoke-1'})
second = client.post(hook, content=b'{"smoke": true}', headers={'Content-Type': 'application/json', 'X-Event-Id': 'smoke-1'})
check('a webhook is accepted (202) and its duplicate is recognised (200)', (first.status_code, second.status_code) == (202, 200), (first.status_code, second.status_code))
check('an unknown webhook token is refused', client.post('/hooks/not-a-token/', content=b'{}').status_code == 404)

bad_endpoint = make_endpoint(project['id'], 'demo fails', '/demo-sink/always-fails/', attempts=1)
response = api('POST', '/endpoints/%s/send-test/' % bad_endpoint['id'])
failed = wait_for(response.json().get('event_id'), {'failed', 'delivered'}, 60)
check('a failing destination ends as failed after its attempts', failed.get('status') == 'failed', failed.get('status'))

response = api('POST', '/events/%s/diagnosis/' % failed['id'])
check('a diagnosis is requested', response.status_code in (200, 202), response.text)
diagnosis, deadline = {}, time.time() + 60
while time.time() < deadline:
    diagnosis = api('GET', '/events/%s/diagnosis/' % failed['id']).json()
    if diagnosis.get('status') in ('ready', 'error'):
        break
    time.sleep(2)
result = diagnosis.get('result') or {}
check('the diagnosis is ready and structured', diagnosis.get('status') == 'ready' and result.get('recommended_steps') and result.get('confidence'), diagnosis)
check('asking again returns the stored diagnosis', api('POST', '/events/%s/diagnosis/' % failed['id']).status_code == 200)
check('replay of the failed event is accepted', api('POST', '/events/%s/replay/' % failed['id'], json={}).status_code == 202)

summary = api('GET', '/projects/%s/dashboard/summary/?range=24h' % project['id']).json()
check('the dashboard reflects real events', summary.get('total', 0) >= 3 and summary.get('delivered', 0) >= 1, summary)
check('feedback is accepted', api('POST', '/feedback/', json={'context': 'smoke', 'rating': 5}).status_code == 201)
actions = [row['action'] for row in api('GET', '/projects/%s/audit-log/' % project['id']).json().get('results', [])]
check('the audit log recorded the actions', 'endpoint.created' in actions and 'event.replayed' in actions, actions)

if args.with_retry:
    flaky = make_endpoint(project['id'], 'demo flaky', '/demo-sink/flaky/')
    response = api('POST', '/endpoints/%s/send-test/' % flaky['id'])
    print('...waiting up to 3 minutes for the first retry (about a minute after the first failure)')
    retried = wait_for(response.json().get('event_id'), {'delivered', 'failed'}, 180)
    check('a failed first attempt is retried and then delivered', retried.get('status') == 'delivered' and retried.get('attempt_count') == 2, retried.get('status'))

other = httpx.Client(base_url=base, timeout=30, verify=not args.insecure)
response = other.post('/api/v1/auth/register/', json={'email': 'smoke-b-%s@example.com' % uuid.uuid4().hex[:8], 'password': password, 'display_name': 'B'})
other_headers = {'Authorization': 'Bearer ' + response.json().get('access', '')}
check('a second user cannot see the first user\'s project', other.get('/api/v1/projects/%s/' % project['id'], headers=other_headers).status_code == 404)

check('cleanup: the project is deleted', api('DELETE', '/projects/%s/' % project['id']).status_code == 204)
print('\n%s' % ('ALL CHECKS PASSED' if not failures else 'FAILED: ' + ', '.join(failures)))
sys.exit(1 if failures else 0)
