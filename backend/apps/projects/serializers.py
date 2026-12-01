import re
import secrets

from django.conf import settings
from rest_framework import serializers

from apps.core import ssrf
from apps.core.crypto import encrypt

from .models import Endpoint, Project

ALLOWED_MODES = {
    'github': {'github', 'none'},
    'stripe': {'stripe', 'none'},
    'generic': {'generic_hmac', 'none'},
}

RESERVED_HEADERS = {
    'host', 'content-length', 'content-type', 'user-agent', 'transfer-encoding', 'connection', 'accept-encoding',
}
HEADER_NAME = re.compile(r'^[A-Za-z0-9-]{1,100}$')


class ProjectSerializer(serializers.ModelSerializer):
    endpoint_count = serializers.SerializerMethodField()
    events_24h = serializers.SerializerMethodField()
    failed_24h = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = [
            'id', 'name', 'description', 'retention_days', 'created_at', 'updated_at',
            'endpoint_count', 'events_24h', 'failed_24h',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_endpoint_count(self, obj):
        value = getattr(obj, 'endpoint_count', None)
        return value if value is not None else obj.endpoints.count()

    def get_events_24h(self, obj):
        return getattr(obj, 'events_24h', 0)

    def get_failed_24h(self, obj):
        return getattr(obj, 'failed_24h', 0)

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('This field may not be blank.')
        existing = Project.objects.filter(owner=self.context['request'].user, name__iexact=value)
        if self.instance is not None:
            existing = existing.exclude(pk=self.instance.pk)
        if existing.exists():
            raise serializers.ValidationError('You already have a project with this name.')
        return value


class EndpointSerializer(serializers.ModelSerializer):
    destination_url = serializers.CharField(max_length=2000, allow_blank=False)
    project_id = serializers.UUIDField(read_only=True)
    receive_url = serializers.SerializerMethodField()
    has_destination_header = serializers.SerializerMethodField()
    has_inbound_secret = serializers.SerializerMethodField()
    inbound_secret = serializers.CharField(
        write_only=True, required=False, allow_blank=True, trim_whitespace=False
    )
    destination_header_value = serializers.CharField(
        write_only=True, required=False, allow_blank=True, trim_whitespace=False
    )

    class Meta:
        model = Endpoint
        fields = [
            'id', 'project_id', 'name', 'provider', 'verification_mode', 'receive_url',
            'destination_url', 'destination_header_name', 'has_destination_header',
            'has_inbound_secret', 'inbound_secret', 'destination_header_value',
            'timeout_seconds', 'max_attempts', 'is_active', 'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.revealed_secrets = {}  # shown to the user exactly once, never stored in clear

    def get_receive_url(self, obj):
        return settings.PUBLIC_BASE_URL.rstrip('/') + '/hooks/' + obj.receive_token + '/'

    def get_has_destination_header(self, obj):
        return bool(obj.destination_header_name and obj.destination_header_value_enc)

    def get_has_inbound_secret(self, obj):
        return bool(obj.inbound_secret_enc)

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('This field may not be blank.')
        return value

    def validate_destination_url(self, value):
        from urllib.parse import urlparse
        parsed = urlparse(value)
        if parsed.scheme not in ('http', 'https') or not parsed.hostname:
            raise serializers.ValidationError('Enter a valid URL.')
        try:
            ssrf.validate_destination_url(value)
        except ssrf.DestinationNotAllowed as exc:
            raise serializers.ValidationError(str(exc))
        return value

    def validate_destination_header_name(self, value):
        if not value:
            return value
        if not HEADER_NAME.match(value):
            raise serializers.ValidationError('Use letters, digits and hyphens only.')
        lower = value.lower()
        if lower in RESERVED_HEADERS or lower.startswith('x-hookrelay-'):
            raise serializers.ValidationError('This header name is reserved.')
        return value

    def validate_destination_header_value(self, value):
        if '\r' in value or '\n' in value:
            raise serializers.ValidationError('Header values cannot contain line breaks.')
        return value

    def validate(self, attrs):
        instance = self.instance
        provider = attrs.get('provider', instance.provider if instance else None)
        mode = attrs.get(
            'verification_mode',
            instance.verification_mode if instance else Endpoint.VerificationMode.NONE,
        )
        if mode not in ALLOWED_MODES[provider]:
            raise serializers.ValidationError(
                {'verification_mode': ['This verification mode does not match the provider.']}
            )
        has_secret = bool(attrs.get('inbound_secret')) or bool(instance and instance.inbound_secret_enc)
        if mode in ('github', 'stripe') and not has_secret:
            raise serializers.ValidationError(
                {'inbound_secret': ['The signing secret is required for this verification mode.']}
            )
        header_name = attrs.get(
            'destination_header_name', instance.destination_header_name if instance else ''
        )
        has_value = bool(attrs.get('destination_header_value')) or bool(
            instance and instance.destination_header_value_enc
        )
        if header_name and not has_value:
            raise serializers.ValidationError(
                {'destination_header_value': ['A value is required when a header name is set.']}
            )
        if attrs.get('destination_header_value') and not header_name:
            raise serializers.ValidationError(
                {'destination_header_name': ['A header name is required when a value is set.']}
            )
        return attrs

    def create(self, validated_data):
        inbound = validated_data.pop('inbound_secret', '')
        header_value = validated_data.pop('destination_header_value', '')
        mode = validated_data.get('verification_mode', Endpoint.VerificationMode.NONE)
        if mode == Endpoint.VerificationMode.GENERIC_HMAC and not inbound:
            inbound = secrets.token_urlsafe(32)
            self.revealed_secrets['inbound_secret'] = inbound
        signing_secret = 'whsec_' + secrets.token_urlsafe(32)
        self.revealed_secrets['outbound_signing_secret'] = signing_secret
        return Endpoint.objects.create(
            **validated_data,
            inbound_secret_enc=encrypt(inbound) if inbound and mode != 'none' else '',
            destination_header_value_enc=encrypt(header_value) if header_value else '',
            outbound_signing_secret_enc=encrypt(signing_secret),
        )

    def update(self, instance, validated_data):
        inbound = validated_data.pop('inbound_secret', '')
        header_value = validated_data.pop('destination_header_value', '')
        mode = validated_data.get('verification_mode', instance.verification_mode)
        if mode == Endpoint.VerificationMode.GENERIC_HMAC and not inbound and not instance.inbound_secret_enc:
            inbound = secrets.token_urlsafe(32)
            self.revealed_secrets['inbound_secret'] = inbound
        if inbound and mode != 'none':
            instance.inbound_secret_enc = encrypt(inbound)
        if header_value:
            instance.destination_header_value_enc = encrypt(header_value)
        if validated_data.get('destination_header_name') == '':
            instance.destination_header_value_enc = ''
        return super().update(instance, validated_data)
