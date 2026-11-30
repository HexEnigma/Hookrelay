import uuid

from django.conf import settings
from django.db import models


class AIDiagnosis(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending'
        READY = 'ready'
        ERROR = 'error'

    class Source(models.TextChoices):
        LLM = 'llm'
        RULES = 'rules_fallback'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey('events.Event', on_delete=models.CASCADE, related_name='diagnoses')
    fingerprint = models.CharField(max_length=64)  # hash of the failure facts this diagnosis is about
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.PENDING)
    source = models.CharField(max_length=14, choices=Source.choices, default=Source.RULES)
    provider = models.CharField(max_length=40, blank=True)
    model = models.CharField(max_length=100, blank=True)
    result = models.JSONField(null=True, blank=True)
    failure_class = models.CharField(max_length=30, blank=True)
    input_chars = models.PositiveIntegerField(default=0)
    input_tokens = models.PositiveIntegerField(null=True, blank=True)
    output_tokens = models.PositiveIntegerField(null=True, blank=True)
    error_message = models.CharField(max_length=300, blank=True)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'ai_diagnoses'
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(fields=['event', 'fingerprint'], name='uniq_diagnosis_event_fingerprint'),
        ]
