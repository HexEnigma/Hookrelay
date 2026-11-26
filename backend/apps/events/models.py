import uuid

from django.db import models
from django.db.models import Q
from django.utils import timezone


class Event(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending'
        IN_PROGRESS = 'in_progress'
        RETRYING = 'retrying'
        DELIVERED = 'delivered'
        FAILED = 'failed'
        REJECTED = 'rejected'

    class Verification(models.TextChoices):
        VERIFIED = 'verified'
        UNVERIFIED = 'unverified'
        FAILED = 'failed'

    class Trigger(models.TextChoices):
        AUTO = 'auto'
        REPLAY = 'replay'
        TEST = 'test'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # project is denormalised on purpose: the busiest query (a project's events) needs no join.
    project = models.ForeignKey('projects.Project', on_delete=models.CASCADE, related_name='events')
    endpoint = models.ForeignKey('projects.Endpoint', on_delete=models.CASCADE, related_name='events')
    received_at = models.DateTimeField(default=timezone.now)
    source_event_id = models.CharField(max_length=255, null=True, blank=True)
    event_type = models.CharField(max_length=100, blank=True)
    verification_status = models.CharField(max_length=12, choices=Verification.choices)
    headers = models.JSONField(default=dict, blank=True)  # allow-listed and redacted
    content_type = models.CharField(max_length=200, blank=True)
    body = models.BinaryField(blank=True, default=b'')  # the exact bytes received
    body_size = models.PositiveIntegerField(default=0)
    body_sha256 = models.CharField(max_length=64, blank=True)
    source_ip = models.GenericIPAddressField(null=True, blank=True)

    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    attempt_count = models.PositiveSmallIntegerField(default=0)  # lifetime total
    run_attempts = models.PositiveSmallIntegerField(default=0)  # attempts since the last start or replay
    run_trigger = models.CharField(max_length=8, choices=Trigger.choices, default=Trigger.AUTO)
    next_attempt_at = models.DateTimeField(null=True, blank=True)
    locked_until = models.DateTimeField(null=True, blank=True)
    last_attempt_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-received_at']
        constraints = [
            models.UniqueConstraint(
                fields=['endpoint', 'source_event_id'],
                condition=Q(source_event_id__isnull=False),
                name='uniq_event_endpoint_source_id',
            ),
        ]
        indexes = [
            models.Index(fields=['project', '-received_at'], name='idx_event_project_time'),
            models.Index(fields=['project', 'status', '-received_at'], name='idx_event_project_status'),
            models.Index(fields=['endpoint', '-received_at'], name='idx_event_endpoint_time'),
            # Small partial index for the sweeper: only events that are waiting to be delivered.
            models.Index(
                fields=['next_attempt_at'],
                condition=Q(status__in=['pending', 'retrying']),
                name='idx_event_due',
            ),
        ]

    def __str__(self):
        return str(self.id)


class DeliveryAttempt(models.Model):
    class Outcome(models.TextChoices):
        SUCCESS = 'success'
        HTTP_ERROR = 'http_error'
        TIMEOUT = 'timeout'
        CONNECTION_ERROR = 'connection_error'
        TLS_ERROR = 'tls_error'
        BLOCKED = 'blocked'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='attempts')
    attempt_number = models.PositiveSmallIntegerField()
    trigger = models.CharField(max_length=8, choices=Event.Trigger.choices, default=Event.Trigger.AUTO)
    started_at = models.DateTimeField()
    duration_ms = models.PositiveIntegerField(default=0)
    destination_host = models.CharField(max_length=255, blank=True)
    resolved_ip = models.GenericIPAddressField(null=True, blank=True)
    status_code = models.PositiveSmallIntegerField(null=True, blank=True)
    outcome = models.CharField(max_length=20, choices=Outcome.choices)
    error_message = models.CharField(max_length=500, blank=True)
    response_headers = models.JSONField(default=dict, blank=True)
    response_snippet = models.TextField(blank=True)  # first 4 KB, redacted
    retryable = models.BooleanField(default=False)
    scheduled_retry_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['attempt_number']
        constraints = [
            models.UniqueConstraint(fields=['event', 'attempt_number'], name='uniq_attempt_event_number'),
        ]
