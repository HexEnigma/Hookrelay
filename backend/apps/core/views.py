import redis
from django.conf import settings
from django.db import connection
from django.http import HttpResponseNotFound, HttpResponseServerError
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .errors import error_response


def _queue_status():
    # Redis is only a wake-up signal, so a Redis problem is 'degraded', not an outage.
    try:
        client = redis.Redis.from_url(
            settings.REDIS_URL, socket_connect_timeout=0.5, socket_timeout=0.5
        )
        client.ping()
        return 'ok'
    except Exception:
        return 'degraded'


@api_view(['GET'])
@authentication_classes([])
@permission_classes([AllowAny])
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
    except Exception:
        return Response({'status': 'error', 'database': 'error', 'queue': 'unknown'}, status=503)
    return Response({'status': 'ok', 'database': 'ok', 'queue': _queue_status()})


def json_not_found(request, exception=None):
    if request.path.startswith(('/api/', '/hooks/')):
        return error_response('not_found', 'Not found.', 404)
    return HttpResponseNotFound('Not found')


def json_server_error(request):
    if request.path.startswith(('/api/', '/hooks/')):
        return error_response('server_error', 'Something went wrong on our side.', 500)
    return HttpResponseServerError('Server error')
