"""A minimal webhook destination for testing HookRelay on your own machine.

Example: python receiver.py --port 9000 --secret whsec_xxx --fail-first 1
"""
import argparse
import hashlib
import hmac
import time
from http.server import BaseHTTPRequestHandler, HTTPServer


def make_handler(secret, fail_first):
    state = {'count': 0, 'seen': set()}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers.get('Content-Length', 0)))
            state['count'] += 1
            event_id = self.headers.get('X-HookRelay-Event-Id', '-')
            attempt = self.headers.get('X-HookRelay-Attempt', '-')
            replay = self.headers.get('X-HookRelay-Replay', 'false')

            if state['count'] <= fail_first:
                print('request %d: event=%s attempt=%s -> 503 (simulated outage)' % (state['count'], event_id, attempt))
                self.send_response(503)
                self.end_headers()
                self.wfile.write(b'Service Unavailable')
                return

            verdict = 'signature not checked (no --secret)'
            if secret:
                timestamp = self.headers.get('X-HookRelay-Timestamp', '')
                expected = 'v1=' + hmac.new(secret.encode(), timestamp.encode() + b'.' + body, hashlib.sha256).hexdigest()
                fresh = timestamp.isdigit() and abs(time.time() - int(timestamp)) <= 300
                ok = fresh and hmac.compare_digest(expected, self.headers.get('X-HookRelay-Signature', ''))
                verdict = 'signature OK' if ok else 'SIGNATURE INVALID'
                if not ok:
                    print('request %d: event=%s -> 401 (%s)' % (state['count'], event_id, verdict))
                    self.send_response(401)
                    self.end_headers()
                    return
            duplicate = event_id in state['seen']
            state['seen'].add(event_id)
            print('request %d: event=%s attempt=%s replay=%s -> 200 (%s)%s' % (
                state['count'], event_id, attempt, replay, verdict, '  DUPLICATE: already processed' if duplicate else '',
            ))
            print('   body: ' + body.decode('utf-8', errors='replace')[:200])
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(b'{"ok": true}')

        def log_message(self, *args):
            pass  # we print our own, clearer lines

    return Handler


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=9000)
    parser.add_argument('--secret', default='', help='your HookRelay signing secret (whsec_...)')
    parser.add_argument('--fail-first', type=int, default=0, help='answer 503 to the first N requests')
    args = parser.parse_args()
    print('Listening on http://127.0.0.1:%d (fail first %d)' % (args.port, args.fail_first))
    HTTPServer(('127.0.0.1', args.port), make_handler(args.secret, args.fail_first)).serve_forever()
