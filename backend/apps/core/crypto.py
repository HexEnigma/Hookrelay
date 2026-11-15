from cryptography.fernet import Fernet
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


def _fernet():
    if not settings.FIELD_ENCRYPTION_KEY:
        raise ImproperlyConfigured('FIELD_ENCRYPTION_KEY is not set.')
    return Fernet(settings.FIELD_ENCRYPTION_KEY.encode())


def encrypt(plain_text):
    return _fernet().encrypt(plain_text.encode()).decode()


def decrypt(token):
    return _fernet().decrypt(token.encode()).decode()
