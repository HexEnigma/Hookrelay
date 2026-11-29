import time
from dataclasses import dataclass, field
from urllib.parse import urlsplit

import httpx

from apps.core.redaction import redact_text

SNIPPET_BYTES = 4096
KEPT_RESPONSE_HEADERS = ('content-type', 'retry-after', 'content-length', 'server')


@dataclass
class DeliveryResult:
    outcome: str  # success, http_error, timeout, connection_error, tls_error, blocked
    status_code: int | None = None
    error_message: str = ''
    response_headers: dict = field(default_factory=dict)
    response_snippet: str = ''
    resolved_ip: str | None = None
    retry_after: str | None = None
    duration_ms: int = 0


def _describe(exc, timeout_seconds):
    text = str(exc).lower()
    if isinstance(exc, httpx.TimeoutException):
        return 'timeout', 'No response within %s s.' % timeout_seconds
    if 'certificate' in text or 'ssl' in text or 'tls' in text:
        return 'tls_error', 'TLS or certificate error while connecting.'
    if 'refused' in text:
        return 'connection_error', 'Connection refused.'
    if 'name or service not known' in text or 'getaddrinfo' in text or 'nodename' in text:
        return 'connection_error', 'DNS lookup failed.'
    return 'connection_error', ('Connection error: ' + str(exc))[:300]


def _target(parts, address, path):
    """Connect to the IP we validated (defeats DNS rebinding) but keep the original Host and TLS name."""
    if address is None:  # local development flag: no pinning
        return parts.geturl(), {}, {}
    ip = str(address)
    host = '[' + ip + ']' if address.version == 6 else ip
    netloc = host + (':' + str(parts.port) if parts.port else '')
    return (
        parts.scheme + '://' + netloc + path,
        {'Host': parts.netloc},
        {'sni_hostname': parts.hostname},
    )


def _post_once(parts, address, path, body, headers, timeout_seconds):
    url, extra_headers, extensions = _target(parts, address, path)
    timeout = httpx.Timeout(connect=5.0, read=float(timeout_seconds), write=float(timeout_seconds), pool=5.0)
    deadline = time.monotonic() + timeout_seconds
    with httpx.Client(timeout=timeout, follow_redirects=False, trust_env=False) as client:
        with client.stream(
            'POST', url, content=body, headers={**headers, **extra_headers}, extensions=extensions
        ) as response:
            chunks, size = [], 0
            for chunk in response.iter_bytes():
                chunks.append(chunk)
                size += len(chunk)
                if size >= SNIPPET_BYTES or time.monotonic() > deadline:
                    break  # we only ever read the first 4 KB of a response
            return response.status_code, response.headers, b''.join(chunks)[:SNIPPET_BYTES]


def send(url, body, headers, timeout_seconds, addresses):
    """POST the event. `addresses` are the validated public IPs (empty list = do not pin)."""
    parts = urlsplit(url)
    path = (parts.path or '/') + ('?' + parts.query if parts.query else '')
    started = time.monotonic()

    def elapsed():
        return int((time.monotonic() - started) * 1000)

    last_error, last_address = None, None
    for address in (addresses or [None]):
        try:
            status, response_headers, snippet = _post_once(parts, address, path, body, headers, timeout_seconds)
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            last_error, last_address = exc, address  # try the next address (for example IPv4 after IPv6)
            continue
        except httpx.HTTPError as exc:
            outcome, message = _describe(exc, timeout_seconds)
            return DeliveryResult(
                outcome=outcome, error_message=message, duration_ms=elapsed(),
                resolved_ip=str(address) if address else None,
            )
        kept = {name: response_headers[name] for name in KEPT_RESPONSE_HEADERS if name in response_headers}
        return DeliveryResult(
            outcome='success' if 200 <= status < 300 else 'http_error',
            status_code=status,
            response_headers=kept,
            response_snippet=redact_text(snippet.decode('utf-8', errors='replace'), SNIPPET_BYTES),
            resolved_ip=str(address) if address else None,
            retry_after=response_headers.get('retry-after'),
            duration_ms=elapsed(),
        )
    outcome, message = _describe(last_error, timeout_seconds)
    return DeliveryResult(
        outcome=outcome, error_message=message, duration_ms=elapsed(),
        resolved_ip=str(last_address) if last_address else None,
    )
