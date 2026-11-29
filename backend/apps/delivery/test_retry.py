from datetime import datetime, timezone

import pytest

from apps.delivery.retry import backoff_seconds, is_retryable, next_delay_seconds, parse_retry_after
from apps.delivery.signing import sign


@pytest.mark.parametrize('attempts_done, base', [(1, 60), (2, 300), (3, 1800), (4, 7200), (5, 21600), (6, 21600), (9, 21600)])
def test_backoff_follows_the_schedule_with_plus_minus_20_percent_jitter(attempts_done, base):
    assert backoff_seconds(attempts_done, rng=lambda: 0.0) == pytest.approx(base * 0.8)
    assert backoff_seconds(attempts_done, rng=lambda: 1.0) == pytest.approx(base * 1.2)


@pytest.mark.parametrize('outcome, status, expected', [
    ('timeout', None, True), ('connection_error', None, True), ('tls_error', None, True),
    ('blocked', None, False), ('success', 200, False),
    ('http_error', 408, True), ('http_error', 425, True), ('http_error', 429, True),
    ('http_error', 500, True), ('http_error', 502, True), ('http_error', 503, True),
    ('http_error', 504, True), ('http_error', 599, True),
    ('http_error', 501, False), ('http_error', 505, False),
    ('http_error', 400, False), ('http_error', 401, False), ('http_error', 403, False),
    ('http_error', 404, False), ('http_error', 410, False), ('http_error', 422, False),
    ('http_error', 301, False), ('http_error', 302, False),
])
def test_which_failures_are_retried(outcome, status, expected):
    assert is_retryable(outcome, status) is expected


def test_retry_after_accepts_seconds_or_http_dates_and_is_capped():
    now = datetime(2026, 11, 16, 12, 0, 0, tzinfo=timezone.utc)
    assert parse_retry_after('120') == 120
    assert parse_retry_after('99999') == 3600
    assert parse_retry_after('Mon, 16 Nov 2026 12:02:00 GMT', now=now) == 120
    assert parse_retry_after('Mon, 16 Nov 2026 11:00:00 GMT', now=now) == 0
    assert parse_retry_after('soon') is None
    assert parse_retry_after(None) is None


def test_a_longer_retry_after_overrides_the_backoff_but_a_shorter_one_does_not():
    assert next_delay_seconds(1, retry_after=120, rng=lambda: 0.5) == pytest.approx(120)
    assert next_delay_seconds(1, retry_after=5, rng=lambda: 0.5) == pytest.approx(60)
    assert next_delay_seconds(1, retry_after=None, rng=lambda: 0.5) == pytest.approx(60)


def test_signature_depends_on_secret_timestamp_and_body():
    base = sign('whsec_a', '1700000000', b'{}')
    assert base.startswith('v1=') and len(base) == 3 + 64
    assert sign('whsec_b', '1700000000', b'{}') != base
    assert sign('whsec_a', '1700000001', b'{}') != base
    assert sign('whsec_a', '1700000000', b'{ }') != base
