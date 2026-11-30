import base64
import uuid

from django.utils.dateparse import parse_datetime
from rest_framework.exceptions import ValidationError


def encode_cursor(timestamp, identifier):
    raw = timestamp.isoformat() + '|' + str(identifier)
    return base64.urlsafe_b64encode(raw.encode()).decode()


def decode_cursor(value):
    try:
        stamp, identifier = base64.urlsafe_b64decode(value.encode()).decode().split('|')
        parsed = parse_datetime(stamp)
        if parsed is None:
            raise ValueError
        return parsed, uuid.UUID(identifier)
    except Exception:
        raise ValidationError({'cursor': ['Invalid cursor.']})


def parse_limit(params, default=25):
    try:
        limit = int(params.get('limit', default))
    except ValueError:
        raise ValidationError({'limit': ['Must be a number.']})
    if not 1 <= limit <= 100:
        raise ValidationError({'limit': ['Must be between 1 and 100.']})
    return limit
