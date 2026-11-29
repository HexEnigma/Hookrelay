import hashlib
import hmac


def sign(secret, timestamp, body):
    """X-HookRelay-Signature value: v1= + HMAC-SHA256(secret, '<timestamp>.<raw body>')."""
    mac = hmac.new(secret.encode(), timestamp.encode() + b'.' + body, hashlib.sha256)
    return 'v1=' + mac.hexdigest()
