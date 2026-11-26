import pytest

from apps.core.redaction import redact_text


@pytest.mark.parametrize('text, leaked', [
    ('Authorization: Bearer abcdef1234567890', 'abcdef1234567890'),
    ('{"api_key": "sk_live_abcdefgh12345678"}', 'sk_live_abcdefgh12345678'),
    ('token=supersecretvalue123', 'supersecretvalue123'),
    ('signature: v1=' + 'a' * 64, 'a' * 64),
    ('contact admin@example.com for help', 'admin@example.com'),
    ('key ' + 'Zx9' * 20, 'Zx9' * 20),
])
def test_credentials_are_masked(text, leaked):
    assert leaked not in redact_text(text)


def test_ordinary_text_is_unchanged():
    assert redact_text('503 Service Unavailable') == '503 Service Unavailable'


def test_output_is_truncated():
    assert len(redact_text('a b ' * 5000, max_length=100)) <= 100
