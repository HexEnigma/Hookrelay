import hashlib
import hmac
import time

TOLERANCE_SECONDS = 300


def _hmac_hex(secret, payload):
    return hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()


def _matches(expected_hex, header_value, prefix='sha256='):
    if not header_value or not header_value.startswith(prefix):
        return False
    return hmac.compare_digest(expected_hex, header_value[len(prefix):].strip())


def _fresh(timestamp, now):
    if not timestamp or not timestamp.isdigit():
        return False
    current = time.time() if now is None else now
    return abs(current - int(timestamp)) <= TOLERANCE_SECONDS


def verify_github(secret, body, headers, now=None):
    """X-Hub-Signature-256: sha256=<hex of HMAC-SHA256(secret, raw body)>. GitHub sends no timestamp."""
    return _matches(_hmac_hex(secret, body), headers.get('X-Hub-Signature-256'))


def verify_stripe(secret, body, headers, now=None):
    """Stripe-Signature: t=<unix>,v1=<hex of HMAC-SHA256(secret, '<t>.<raw body>')>; 5 minute tolerance."""
    timestamp = None
    signatures = []
    for item in (headers.get('Stripe-Signature') or '').split(','):
        key, _, value = item.strip().partition('=')
        if key == 't':
            timestamp = value
        elif key == 'v1':
            signatures.append(value)
    if not signatures or not _fresh(timestamp, now):
        return False
    expected = _hmac_hex(secret, timestamp.encode() + b'.' + body)
    return any(hmac.compare_digest(expected, candidate) for candidate in signatures)


def verify_generic(secret, body, headers, now=None):
    """X-Signature: sha256=<hex>. With an X-Timestamp header the signed text is '<timestamp>.<body>'."""
    timestamp = headers.get('X-Timestamp')
    payload = body
    if timestamp is not None:
        if not _fresh(timestamp, now):
            return False
        payload = timestamp.encode() + b'.' + body
    return _matches(_hmac_hex(secret, payload), headers.get('X-Signature'))


VERIFIERS = {
    'github': verify_github,
    'stripe': verify_stripe,
    'generic_hmac': verify_generic,
}
