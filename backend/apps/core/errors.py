import uuid

from django.http import JsonResponse
from rest_framework import exceptions
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

CODE_BY_STATUS = {
    400: 'validation_error',
    401: 'unauthenticated',
    403: 'forbidden',
    404: 'not_found',
    405: 'method_not_allowed',
    409: 'conflict',
    413: 'payload_too_large',
    415: 'unsupported_media_type',
    429: 'rate_limited',
}


def _flatten(data, prefix=''):
    """Turn DRF's nested error structure into {'field': ['message', ...]}."""
    out = {}
    if isinstance(data, dict):
        for key, value in data.items():
            name = prefix + str(key)
            if isinstance(value, dict):
                out.update(_flatten(value, prefix=name + '.'))
            elif isinstance(value, (list, tuple)):
                out[name] = [str(item) for item in value]
            else:
                out[name] = [str(value)]
    elif isinstance(data, (list, tuple)):
        out['non_field_errors'] = [str(item) for item in data]
    else:
        out['non_field_errors'] = [str(data)]
    return out


def _detail_to_message(detail):
    """DRF's exc.detail can be a string, a dict of errors, or a nested dict (SimpleJWT)."""
    if isinstance(detail, dict) and 'detail' in detail:
        return str(detail['detail'])
    if isinstance(detail, dict):
        parts = []
        for key, value in detail.items():
            if isinstance(value, (list, tuple)) and value:
                parts.append(key + ': ' + str(value[0]))
            else:
                parts.append(key + ': ' + str(value))
        return '; '.join(parts) if parts else 'Request failed.'
    return str(detail)


def api_exception_handler(exc, context):
    # DRF downgrades AuthenticationFailed to 403 when no authenticator supplies a
    # WWW-Authenticate header (views with authentication_classes = []). Our API
    # contract specifies 401 for bad credentials and expired sessions, so restore it.
    if isinstance(exc, exceptions.AuthenticationFailed) and exc.status_code == 403:
        exc.status_code = 401

    response = drf_exception_handler(exc, context)
    if response is None:
        return None  # unhandled exceptions become Django's 500 response

    status_code = response.status_code
    code = CODE_BY_STATUS.get(status_code, 'server_error' if status_code >= 500 else 'error')
    fields = {}
    if isinstance(exc, exceptions.ValidationError):
        fields = _flatten(response.data)
        message = 'Please correct the highlighted fields.'
    else:
        message = _detail_to_message(getattr(exc, 'detail', 'Request failed.'))

    headers = {key: value for key, value in response.items() if key in ('Retry-After', 'WWW-Authenticate')}
    body = {
        'error': {
            'code': code,
            'message': message,
            'fields': fields,
            'request_id': str(uuid.uuid4()),
        }
    }
    return Response(body, status=status_code, headers=headers)


def error_response(code, message, status, fields=None):
    return JsonResponse(
        {'error': {'code': code, 'message': message, 'fields': fields or {}, 'request_id': str(uuid.uuid4())}},
        status=status,
    )
