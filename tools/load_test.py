"""Send many signed webhooks at once and report latency.

Example: python load_test.py http://127.0.0.1:8000/hooks/TOKEN/ --secret gh-secret --count 300 --concurrency 20
"""
import argparse
import hashlib
import hmac
import json
import statistics
import time
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import httpx

parser = argparse.ArgumentParser()
parser.add_argument('url')
parser.add_argument('--secret', default='')
parser.add_argument('--count', type=int, default=300)
parser.add_argument('--concurrency', type=int, default=20)
args = parser.parse_args()


def send(client):
    body = json.dumps({'n': uuid.uuid4().hex}).encode()
    headers = {'Content-Type': 'application/json', 'X-GitHub-Event': 'push', 'X-GitHub-Delivery': uuid.uuid4().hex}
    if args.secret:
        headers['X-Hub-Signature-256'] = 'sha256=' + hmac.new(args.secret.encode(), body, hashlib.sha256).hexdigest()
    started = time.perf_counter()
    try:
        code = client.post(args.url, content=body, headers=headers).status_code
    except httpx.HTTPError:
        code = 0
    return code, (time.perf_counter() - started) * 1000


begin = time.perf_counter()
with httpx.Client(timeout=15) as client, ThreadPoolExecutor(args.concurrency) as pool:
    results = list(pool.map(lambda _: send(client), range(args.count)))
duration = time.perf_counter() - begin
latencies = sorted(ms for _, ms in results)
print('status codes:', dict(Counter(code for code, _ in results)))
print('throughput: %.1f requests/s' % (args.count / duration))
print('latency ms: p50=%.0f p95=%.0f p99=%.0f max=%.0f' % (
    statistics.median(latencies), latencies[int(len(latencies) * 0.95) - 1],
    latencies[int(len(latencies) * 0.99) - 1], latencies[-1]))
