import hashlib
import json

from apps.core.redaction import redact_text

MAX_ATTEMPTS_SENT = 6
DOWNGRADE = {'high': 'medium', 'medium': 'low', 'low': 'low'}


def classify_attempt(attempt):
    if attempt.outcome == 'blocked':
        return 'blocked_destination'
    if attempt.outcome == 'tls_error':
        return 'tls_error'
    if attempt.outcome == 'timeout':
        return 'timeout'
    if attempt.outcome == 'connection_error':
        text = (attempt.error_message or '').lower()
        if 'dns' in text:
            return 'dns_failure'
        return 'connection_refused' if 'refused' in text else 'unknown'
    code = attempt.status_code
    if code is None:
        return 'unknown'
    if 300 <= code < 400:
        return 'redirect'
    named = {400: 'http_400', 401: 'http_401', 403: 'http_403', 404: 'http_404', 429: 'rate_limited'}
    if code in named:
        return named[code]
    if 400 <= code < 500:
        return 'http_4xx_other'
    return 'http_5xx' if 500 <= code < 600 else 'unknown'


def analyse(attempts):
    recent = list(attempts)[-MAX_ATTEMPTS_SENT:]
    classes = [classify_attempt(attempt) for attempt in recent]
    return {
        'failure_class': classes[-1] if classes else 'unknown',
        'stable': len(set(classes)) <= 1,
        'attempt_count': len(recent),
        'classes': classes,
    }


def fingerprint(attempts):
    """Changes whenever a new attempt is recorded, so a diagnosis never silently goes stale."""
    recent = list(attempts)[-MAX_ATTEMPTS_SENT:]
    facts = [[a.attempt_number, a.outcome, a.status_code] for a in recent]
    return hashlib.sha256(json.dumps(facts).encode()).hexdigest()


TEMPLATES = {
    'connection_refused': {
        'summary': 'The destination refused the connection.',
        'cause': 'The application at the destination is not running, is not listening on that host and port, or a firewall is blocking HookRelay.',
        'steps': ['Check that your application is running and reachable from the internet.', 'Confirm the destination URL, host and port in the endpoint settings.', 'Check firewall or hosting rules that might block outside requests.', 'After fixing it, replay the event.'],
        'nature': 'configuration', 'confidence': 'high',
        'caveats': 'HookRelay cannot see inside your network; this is inferred from the connection error only.',
    },
    'dns_failure': {
        'summary': 'The destination host name could not be resolved.',
        'cause': 'The host name in the destination URL is misspelled, has no DNS record yet, or its DNS is temporarily failing.',
        'steps': ['Check the spelling of the host name in the destination URL.', 'Look the name up with a DNS tool to confirm it resolves publicly.', 'Replay the event once the name resolves.'],
        'nature': 'configuration', 'confidence': 'medium',
        'caveats': 'A short DNS outage at your provider looks identical to a wrong name.',
    },
    'timeout': {
        'summary': 'The destination did not answer within the timeout.',
        'cause': 'Your application is too slow to respond, is overloaded, or does heavy work before replying.',
        'steps': ['Return a 2xx response quickly and process the event in the background.', 'Check your application logs for slow requests around the attempt times.', 'If the work truly needs longer, raise the endpoint timeout (up to 30 seconds).', 'Replay the event once the endpoint responds quickly.'],
        'nature': 'temporary', 'confidence': 'medium',
        'caveats': 'A timeout can also come from a network problem between HookRelay and your server.',
    },
    'tls_error': {
        'summary': 'A secure connection to the destination could not be established.',
        'cause': 'The destination certificate is expired, self-signed, issued for another name, or the chain is incomplete.',
        'steps': ['Open the destination in a browser and check the certificate.', 'Renew or correct the certificate so it matches the host name.', 'Replay the event afterwards.'],
        'nature': 'configuration', 'confidence': 'medium',
        'caveats': 'HookRelay reports the failure class only, not the full certificate details.',
    },
    'http_400': {
        'summary': 'The destination rejected the request as malformed (HTTP 400).',
        'cause': 'Your application could not parse or accept this payload, or it expects a different content type or format.',
        'steps': ['Open the event payload and compare it with what your handler expects.', 'Check your application logs for the validation error behind the 400.', 'Fix the handler, then replay the event.'],
        'nature': 'configuration', 'confidence': 'medium',
        'caveats': 'Only your server can say which field it disliked.',
    },
    'http_401': {
        'summary': 'The destination rejected the request as unauthorised (HTTP 401).',
        'cause': 'The destination expects credentials that the request does not carry, or the configured credential is wrong or expired.',
        'steps': ['In the endpoint settings, add or update the destination header (for example Authorization).', 'Check that the credential has not expired or been rotated.', 'Replay the event after saving the new settings.'],
        'nature': 'configuration', 'confidence': 'high',
        'caveats': 'A destination may use 401 for other rejections as well.',
    },
    'http_403': {
        'summary': 'The destination refused the request as forbidden (HTTP 403).',
        'cause': 'A firewall, web application firewall or access rule blocks HookRelay, or the credential lacks permission.',
        'steps': ['Check access rules and firewalls in front of your application.', 'Confirm the credential in the destination header has the needed permission.', 'Replay the event after adjusting the rule.'],
        'nature': 'configuration', 'confidence': 'medium',
        'caveats': 'The same status is used for many different kinds of refusal.',
    },
    'http_404': {
        'summary': 'The destination says the requested path does not exist (HTTP 404).',
        'cause': 'The destination URL path is wrong, or your application has no route that accepts this POST request.',
        'steps': ['Compare the destination URL with the route your application exposes for webhooks.', 'Check that the route accepts POST requests and is deployed.', 'Correct the URL in the endpoint settings and replay the event.'],
        'nature': 'configuration', 'confidence': 'high',
        'caveats': 'A 404 can also come from a proxy that does not forward this path.',
    },
    'http_4xx_other': {
        'summary': 'The destination rejected the request with a client error.',
        'cause': 'The destination considers the request invalid or not allowed, and this kind of error normally does not fix itself.',
        'steps': ['Look at the response details in the attempt and in your application logs.', 'Fix the cause on the destination side, then replay the event.'],
        'nature': 'configuration', 'confidence': 'medium',
        'caveats': 'The status code alone does not say exactly what the destination disliked.',
    },
    'rate_limited': {
        'summary': 'The destination asked HookRelay to slow down (HTTP 429).',
        'cause': 'Your application or a service in front of it limits how many requests it accepts in a period.',
        'steps': ['Raise or exempt the limit for HookRelay requests if you can.', 'Otherwise wait: HookRelay retries automatically and respects Retry-After.', 'Replay the event if it has already failed.'],
        'nature': 'temporary', 'confidence': 'high',
        'caveats': 'A burst of events can trigger this even when your normal traffic is low.',
    },
    'http_5xx': {
        'summary': 'The destination answered with a server error (HTTP 5xx).',
        'cause': 'Your application or a service in front of it (a proxy or hosting platform) is failing or temporarily unavailable.',
        'steps': ['Open your application logs at the attempt times and look for the error.', 'Check whether your hosting platform had an outage or a deploy in progress.', 'Fix the underlying error, then replay the event.'],
        'nature': 'temporary', 'confidence': 'medium',
        'caveats': 'The response text is only a hint; the real cause is in your server logs.',
    },
    'redirect': {
        'summary': 'The destination answered with a redirect, which HookRelay does not follow.',
        'cause': 'The destination URL has moved (for example from http to https or to a new path).',
        'steps': ['Open the destination URL in a browser to see where it redirects.', 'Update the endpoint to the final address and replay the event.'],
        'nature': 'configuration', 'confidence': 'high',
        'caveats': 'Redirects are never followed, as a security measure.',
    },
    'blocked_destination': {
        'summary': 'HookRelay refused to send to this destination for safety reasons.',
        'cause': 'The destination host resolves to a private or reserved address, which is not allowed.',
        'steps': ['Use a publicly reachable https address for the destination.', 'If you are testing locally, expose your app with a tunnel and use that public address.'],
        'nature': 'configuration', 'confidence': 'high',
        'caveats': 'This protects internal networks from being reached through HookRelay.',
    },
    'unknown': {
        'summary': 'The delivery failed, but the evidence does not point to one cause.',
        'cause': 'There is not enough information to say.',
        'steps': ['Open the attempt details and your application logs.', 'Replay the event to see whether the problem persists.'],
        'nature': 'unknown', 'confidence': 'low',
        'caveats': 'Treat this as a starting point, not a conclusion.',
    },
}


def _describe(attempt):
    if attempt.status_code is not None:
        label = 'HTTP %d' % attempt.status_code
    else:
        label = redact_text((attempt.error_message or attempt.outcome).rstrip('.'), 120)
    return 'Attempt %d: %s' % (attempt.attempt_number, label)


def rule_based_result(attempts, analysis=None):
    analysis = analysis or analyse(attempts)
    template = TEMPLATES[analysis['failure_class']]
    recent = list(attempts)[-MAX_ATTEMPTS_SENT:]
    evidence = []
    if recent:
        evidence.append({'attempt_number': recent[0].attempt_number, 'detail': _describe(recent[0])})
        if len(recent) > 1:
            evidence.append({'attempt_number': recent[-1].attempt_number, 'detail': _describe(recent[-1])})
        pattern = 'the same failure every time' if analysis['stable'] else 'the failure changed between attempts'
        evidence.append({
            'attempt_number': recent[-1].attempt_number,
            'detail': '%d attempt(s) analysed; %s' % (len(recent), pattern),
        })
    confidence = template['confidence'] if analysis['stable'] else DOWNGRADE[template['confidence']]
    return {
        'summary': template['summary'],
        'likely_cause': template['cause'],
        'evidence': evidence,
        'recommended_steps': list(template['steps']),
        'failure_nature': template['nature'],
        'confidence': confidence,
        'caveats': template['caveats'],
    }
