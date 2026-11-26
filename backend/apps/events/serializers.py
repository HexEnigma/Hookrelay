import json

from rest_framework import serializers

from .models import DeliveryAttempt, Event


class AttemptSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeliveryAttempt
        fields = [
            'id', 'attempt_number', 'trigger', 'started_at', 'duration_ms', 'destination_host',
            'status_code', 'outcome', 'error_message', 'response_headers', 'response_snippet',
            'retryable', 'scheduled_retry_at',
        ]


class EventSummarySerializer(serializers.ModelSerializer):
    endpoint_id = serializers.UUIDField(read_only=True)
    endpoint_name = serializers.CharField(source='endpoint.name', read_only=True)

    class Meta:
        model = Event
        fields = [
            'id', 'endpoint_id', 'endpoint_name', 'received_at', 'event_type', 'source_event_id',
            'verification_status', 'status', 'attempt_count', 'last_attempt_at', 'next_attempt_at',
            'body_size',
        ]


class EventDetailSerializer(EventSummarySerializer):
    project_id = serializers.UUIDField(read_only=True)
    body_text = serializers.SerializerMethodField()
    body_json = serializers.SerializerMethodField()
    body_truncated = serializers.SerializerMethodField()
    attempts = AttemptSerializer(many=True, read_only=True)

    class Meta(EventSummarySerializer.Meta):
        fields = EventSummarySerializer.Meta.fields + [
            'project_id', 'content_type', 'headers', 'body_text', 'body_json', 'body_truncated',
            'delivered_at', 'attempts',
        ]

    def _text(self, obj):
        raw = bytes(obj.body)
        if not raw:
            return None
        try:
            return raw.decode('utf-8')
        except UnicodeDecodeError:
            return None  # binary payload: the UI shows size only

    def get_body_text(self, obj):
        return self._text(obj)

    def get_body_json(self, obj):
        text = self._text(obj)
        if text is None:
            return None
        try:
            return json.loads(text)
        except ValueError:
            return None

    def get_body_truncated(self, obj):
        return False  # bodies are capped at ingestion, so nothing is truncated for display
