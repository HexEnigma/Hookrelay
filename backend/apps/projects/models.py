import secrets
import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


def generate_receive_token():
    return secrets.token_urlsafe(32)  # 43 URL-safe characters, unguessable


class Project(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='projects'
    )
    name = models.CharField(max_length=80)
    description = models.CharField(max_length=500, blank=True)
    retention_days = models.PositiveSmallIntegerField(
        default=30, validators=[MinValueValidator(1), MaxValueValidator(90)]
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(fields=['owner', 'name'], name='uniq_project_owner_name'),
        ]

    def __str__(self):
        return self.name


class Endpoint(models.Model):
    class Provider(models.TextChoices):
        GITHUB = 'github'
        STRIPE = 'stripe'
        GENERIC = 'generic'

    class VerificationMode(models.TextChoices):
        GITHUB = 'github'
        STRIPE = 'stripe'
        GENERIC_HMAC = 'generic_hmac'
        NONE = 'none'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='endpoints')
    name = models.CharField(max_length=80)
    receive_token = models.CharField(
        max_length=64, unique=True, default=generate_receive_token, editable=False
    )
    provider = models.CharField(max_length=20, choices=Provider.choices)
    verification_mode = models.CharField(
        max_length=20, choices=VerificationMode.choices, default=VerificationMode.NONE
    )
    # Secrets are stored encrypted (Fernet); the *_enc suffix marks that.
    inbound_secret_enc = models.TextField(blank=True)
    destination_url = models.URLField(max_length=2000)
    destination_header_name = models.CharField(max_length=100, blank=True)
    destination_header_value_enc = models.TextField(blank=True)
    outbound_signing_secret_enc = models.TextField(blank=True)
    timeout_seconds = models.PositiveSmallIntegerField(
        default=15, validators=[MinValueValidator(5), MaxValueValidator(30)]
    )
    max_attempts = models.PositiveSmallIntegerField(
        default=6, validators=[MinValueValidator(1), MaxValueValidator(10)]
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.name
