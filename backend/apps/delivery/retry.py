import random
from datetime import datetime, timezone as dt_timezone
from email.utils import parsedate_to_datetime

# Delay after the 1st, 2nd, 3rd... failed attempt of a run: 1 min, 5 min, 30 min, 2 h, 6 h (then 6 h).
BACKOFF_SECONDS = [60, 300, 1800, 7200, 21600]
MAX_RETRY_AFTER_SECONDS = 3600
NON_RETRYABLE_5XX = {501, 505}


def backoff_seconds(attempts_done, rng=random.random):
    """Exponential-style backoff with +-20% jitter so many failing events do not retry in lockstep."""
    index = min(max(attempts_done, 1), len(BACKOFF_SECONDS)) - 1
    return BACKOFF_SECONDS[index] * (0.8 + 0.4 * rng())


def parse_retry_after(value, now=None):
    """Retry-After may be a number of seconds or an HTTP date. Capped at one hour."""
    if not value:
        return None
    value = value.strip()
    if value.isdigit():
        seconds = int(value)
    else:
        try:
            when = parsedate_to_datetime(value)
        except (TypeError, ValueError):
            return None
        if when.tzinfo is None:
            when = when.replace(tzinfo=dt_timezone.utc)
        seconds = int((when - (now or datetime.now(dt_timezone.utc))).total_seconds())
    return max(0, min(seconds, MAX_RETRY_AFTER_SECONDS))


def next_delay_seconds(attempts_done, retry_after=None, rng=random.random):
    delay = backoff_seconds(attempts_done, rng)
    if retry_after is not None:
        delay = max(delay, retry_after)  # honour a destination asking us to wait longer
    return delay


def is_retryable(outcome, status_code):
    """Which failures are worth trying again? Temporary conditions yes; configuration errors no."""
    if outcome in ('timeout', 'connection_error', 'tls_error'):
        return True
    if outcome != 'http_error' or status_code is None:
        return False  # success, or blocked by our own SSRF policy
    if status_code in (408, 425, 429):
        return True
    if 500 <= status_code <= 599:
        return status_code not in NON_RETRYABLE_5XX
    return False  # other 4xx and every 3xx (redirects are never followed)
