from types import SimpleNamespace

import pytest

from apps.diagnosis.prompt import validate_result
from apps.diagnosis.rules import TEMPLATES, analyse, classify_attempt, fingerprint, rule_based_result


def attempt(number=1, outcome='http_error', status=None, error=''):
    return SimpleNamespace(attempt_number=number, outcome=outcome, status_code=status, error_message=error)


CASES = [
    ('blocked', None, '', 'blocked_destination'),
    ('tls_error', None, '', 'tls_error'),
    ('timeout', None, '', 'timeout'),
    ('connection_error', None, 'Connection refused.', 'connection_refused'),
    ('connection_error', None, 'DNS lookup failed.', 'dns_failure'),
    ('connection_error', None, 'something odd', 'unknown'),
    ('http_error', 301, '', 'redirect'),
    ('http_error', 400, '', 'http_400'),
    ('http_error', 401, '', 'http_401'),
    ('http_error', 403, '', 'http_403'),
    ('http_error', 404, '', 'http_404'),
    ('http_error', 429, '', 'rate_limited'),
    ('http_error', 418, '', 'http_4xx_other'),
    ('http_error', 500, '', 'http_5xx'),
    ('http_error', 503, '', 'http_5xx'),
    ('http_error', None, '', 'unknown'),
]


@pytest.mark.parametrize('outcome, status, error, expected', CASES)
def test_attempts_are_classified_by_plain_rules(outcome, status, error, expected):
    assert classify_attempt(attempt(1, outcome, status, error)) == expected
    assert expected in TEMPLATES


def test_stability_and_the_latest_attempt_decide_the_class():
    steady = analyse([attempt(1, status=503), attempt(2, status=503)])
    assert steady['stable'] and steady['failure_class'] == 'http_5xx'
    mixed = analyse([attempt(1, status=503), attempt(2, outcome='timeout')])
    assert not mixed['stable'] and mixed['failure_class'] == 'timeout'


def test_confidence_drops_when_the_pattern_is_mixed():
    steady = rule_based_result([attempt(1, status=503), attempt(2, status=503)])
    mixed = rule_based_result([attempt(1, status=503), attempt(2, outcome='timeout')])
    assert steady['confidence'] == 'medium' and mixed['confidence'] == 'low'


@pytest.mark.parametrize('outcome, status, error, expected', CASES)
def test_rule_based_answers_always_pass_the_same_validation_as_model_answers(outcome, status, error, expected):
    attempts = [attempt(1, outcome, status, error), attempt(2, outcome, status, error)]
    result = rule_based_result(attempts)
    assert validate_result(result, {1, 2}) == result


def test_fingerprint_changes_when_a_new_attempt_is_recorded():
    first = [attempt(1, status=503)]
    both = first + [attempt(2, status=503)]
    assert fingerprint(first) == fingerprint(first)
    assert fingerprint(first) != fingerprint(both)
