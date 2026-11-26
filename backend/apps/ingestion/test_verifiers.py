import hashlib
import hmac

from apps.ingestion.verifiers import verify_generic, verify_github, verify_stripe

NOW = 1_700_000_000


def digest(secret, payload):
    return hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()


def test_github_signature():
    body = b'{"zen": "Keep it logically awesome."}'
    good = {'X-Hub-Signature-256': 'sha256=' + digest('s3cret', body)}
    assert verify_github('s3cret', body, good)
    assert not verify_github('wrong', body, good)
    assert not verify_github('s3cret', body + b' ', good)  # one changed byte breaks it
    assert not verify_github('s3cret', body, {})
    assert not verify_github('s3cret', body, {'X-Hub-Signature-256': digest('s3cret', body)})  # missing prefix


def test_stripe_signature_with_tolerance_and_multiple_v1():
    body = b'{"id": "evt_1"}'
    signature = digest('whsec_x', str(NOW).encode() + b'.' + body)
    header = 't=%d,v1=%s,v1=%s' % (NOW, 'f' * 64, signature)
    assert verify_stripe('whsec_x', body, {'Stripe-Signature': header}, now=NOW + 299)
    assert not verify_stripe('whsec_x', body, {'Stripe-Signature': header}, now=NOW + 301)  # too old
    assert not verify_stripe('other', body, {'Stripe-Signature': header}, now=NOW)
    assert not verify_stripe('whsec_x', body, {}, now=NOW)


def test_generic_signature_with_and_without_timestamp():
    body = b'hello'
    plain = {'X-Signature': 'sha256=' + digest('k', body)}
    assert verify_generic('k', body, plain)
    stamped = {
        'X-Signature': 'sha256=' + digest('k', str(NOW).encode() + b'.' + body),
        'X-Timestamp': str(NOW),
    }
    assert verify_generic('k', body, stamped, now=NOW + 10)
    assert not verify_generic('k', body, stamped, now=NOW + 1000)
    assert not verify_generic('k', body, {**stamped, 'X-Timestamp': 'abc'}, now=NOW)
