from rest_framework import serializers

from .models import FeedbackEntry


class FeedbackSerializer(serializers.ModelSerializer):
    message = serializers.CharField(max_length=2000, required=False, allow_blank=True)

    class Meta:
        model = FeedbackEntry
        fields = ['id', 'context', 'rating', 'message']
        read_only_fields = ['id']

    def validate(self, attrs):
        if not attrs.get('rating') and not (attrs.get('message') or '').strip():
            raise serializers.ValidationError({'message': ['Add a rating or a message.']})
        return attrs
