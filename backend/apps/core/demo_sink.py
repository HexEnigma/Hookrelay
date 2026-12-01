from django.conf import settings
from django.core.cache import cache
from django.http import Http404, JsonResponse
from django.views.decorators.csrf import csrf_exempt

from .errors import error_response


def _precheck(request):
    if not settings.DEMO_SINK_ENABLED:
        raise Http404()
    if request.method != 'POST':
        return error_response('method_not_allowed', 'Use POST.', 405)
    return None


@csrf_exempt
def ok(request):
    return _precheck(request) or JsonResponse({'received': True, 'bytes': len(request.body)})


@csrf_exempt
def always_fails(request):
    return _precheck(request) or JsonResponse({'error': 'Service Unavailable (demo)'}, status=503)


@csrf_exempt
def unauthorized(request):
    return _precheck(request) or JsonResponse({'error': 'invalid api key (demo)'}, status=401)


@csrf_exempt
def flaky(request):
    """Fails the first delivery of every event, then accepts it: shows a retry succeeding."""
    early = _precheck(request)
    if early:
        return early
    event_id = request.headers.get('X-HookRelay-Event-Id', '')
    key = 'demo-sink:' + event_id
    already_seen = cache.get(key)
    cache.set(key, True, 3600)
    if event_id and not already_seen:
        return JsonResponse({'error': 'Service Unavailable (demo, first attempt)'}, status=503)
    return JsonResponse({'received': True})
