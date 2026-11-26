import json

# Headers that are safe and useful to keep. Anything that could carry a credential is never stored.
ALLOWED = {
    'content-type', 'user-agent', 'x-github-event', 'x-github-delivery', 'x-github-hook-id',
    'x-event-id', 'x-event-type', 'x-timestamp', 'idempotency-key',
}
BLOCKED_FRAGMENTS = ('secret', 'token', 'key', 'signature', 'auth', 'cookie', 'password', 'forwarded', 'real-ip')


def safe_headers(headers, limit=30):
    stored = {}
    for name, value in headers.items():
        lower = name.lower()
        permitted = lower in ALLOWED or (
            lower.startswith('x-') and not any(fragment in lower for fragment in BLOCKED_FRAGMENTS)
        )
        if permitted and len(stored) < limit:
            stored[lower] = str(value)[:500]
    return stored


def extract_metadata(provider, headers, body):
    """Returns (source_event_id, event_type). The id powers duplicate detection."""
    event_id, event_type = None, ''
    if provider == 'github':
        event_id = headers.get('X-GitHub-Delivery')
        event_type = headers.get('X-GitHub-Event') or ''
    elif provider == 'stripe':
        try:
            payload = json.loads(body)
        except ValueError:
            payload = None
        if isinstance(payload, dict):
            if isinstance(payload.get('id'), str):
                event_id = payload['id']
            if isinstance(payload.get('type'), str):
                event_type = payload['type']
    else:
        event_id = headers.get('X-Event-Id') or headers.get('Idempotency-Key')
        event_type = headers.get('X-Event-Type') or ''
    return (event_id[:255] if event_id else None), event_type[:100]
