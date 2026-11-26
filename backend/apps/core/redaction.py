import re

PLACEHOLDER = '[REDACTED]'

_KEYED_VALUE = re.compile(
    r'(?i)(authorization|api[_-]?key|access[_-]?token|token|secret|password|signature)'
    r'([\x22\x27]?\s*[:=]\s*[\x22\x27]?)([^\s\x22\x27,}&]{6,})'
)
_PATTERNS = [
    (re.compile(r'(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{8,}'), 'Bearer ' + PLACEHOLDER),
    (_KEYED_VALUE, lambda match: match.group(1) + match.group(2) + PLACEHOLDER),
    (re.compile(r'\b(?:sk|pk|rk|whsec)_[A-Za-z0-9_]{8,}'), PLACEHOLDER),
    (re.compile(r'\b[A-Fa-f0-9]{32,}\b'), PLACEHOLDER),
    (re.compile(r'\b[A-Za-z0-9_-]{40,}\b'), PLACEHOLDER),
    (re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}'), '[REDACTED_EMAIL]'),
]


def redact_text(text, max_length=4096):
    """Truncate, then mask bearer tokens, key=value secrets, API keys, long hex or token-like strings and emails."""
    text = (text or '')[:max_length]
    for pattern, replacement in _PATTERNS:
        text = pattern.sub(replacement, text)
    return text
