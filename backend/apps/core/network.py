from django.conf import settings


def client_ip(request):
    """The real client address. With TRUSTED_PROXY_COUNT=1 it is the last X-Forwarded-For entry, which our
    own proxy writes; anything a client puts earlier in the header is ignored."""
    count = settings.TRUSTED_PROXY_COUNT
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR', '')
    if count > 0 and forwarded:
        parts = [part.strip() for part in forwarded.split(',') if part.strip()]
        if len(parts) >= count:
            return parts[-count]
    return request.META.get('REMOTE_ADDR') or None
