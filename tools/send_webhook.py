"""Send a signed test webhook to a HookRelay endpoint.

Example: python send_webhook.py http://127.0.0.1:8000/hooks/TOKEN/ --secret gh-secret
"""
import argparse
import hashlib
import hmac
import json
import time
import uuid

import httpx

parser = argparse.ArgumentParser()
parser.add_argument('url')
parser.add_argument('--provider', choices=['github', 'generic'], default='github')
parser.add_argument('--secret', default='')
parser.add_argument('--event', default='push')
parser.add_argument('--delivery-id', default=None, help='reuse an id to simulate a duplicate delivery')
parser.add_argument('--tamper', action='store_true', help='sign one body but send another (should be rejected)')
args = parser.parse_args()

delivery_id = args.delivery_id or str(uuid.uuid4())
body = json.dumps({'ref': 'refs/heads/main', 'zen': 'Keep it logically awesome.', 'sent_at': time.time()}).encode()
signed_body = body
if args.tamper:
    body = body.replace(b'main', b'evil')

headers = {'Content-Type': 'application/json'}
if args.provider == 'github':
    headers.update({'X-GitHub-Event': args.event, 'X-GitHub-Delivery': delivery_id, 'User-Agent': 'GitHub-Hookshot/test'})
    if args.secret:
        headers['X-Hub-Signature-256'] = 'sha256=' + hmac.new(args.secret.encode(), signed_body, hashlib.sha256).hexdigest()
else:
    stamp = str(int(time.time()))
    headers.update({'X-Event-Id': delivery_id, 'X-Event-Type': args.event, 'X-Timestamp': stamp})
    if args.secret:
        headers['X-Signature'] = 'sha256=' + hmac.new(args.secret.encode(), stamp.encode() + b'.' + signed_body, hashlib.sha256).hexdigest()

response = httpx.post(args.url, content=body, headers=headers, timeout=10)
print('delivery id:', delivery_id)
print('HTTP', response.status_code, response.text)
