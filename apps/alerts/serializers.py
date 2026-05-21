from rest_framework import serializers
from django.utils import timezone
from datetime import timedelta
from .models import EmergencyAlert


class EmergencyAlertSerializer(serializers.ModelSerializer):
    user_name = serializers.ReadOnlyField(source='user.get_full_name')
    user_role = serializers.ReadOnlyField(source='user.role')
    resolved_by_name = serializers.ReadOnlyField(source='resolved_by.get_full_name')
    alert_type_display = serializers.SerializerMethodField()

    class Meta:
        model = EmergencyAlert
        fields = [
            'id', 'user', 'user_name', 'user_role', 'society', 'alert_type',
            'alert_type_display', 'priority', 'location', 'status',
            'created_at', 'resolved_at', 'resolved_by', 'resolved_by_name'
        ]
        read_only_fields = [
            'user', 'society', 'priority', 'location', 'status',
            'created_at', 'resolved_at', 'resolved_by'
        ]

    def get_alert_type_display(self, obj):
        return obj.get_alert_type_display()

    def validate(self, attrs):
        request = self.context.get('request')
        if not request or not request.user.is_authenticated:
            return attrs

        user = request.user
        # Cooldown check: 60 seconds
        cooldown_limit = timezone.now() - timedelta(seconds=60)
        recent_alert = EmergencyAlert.objects.filter(
            user=user,
            created_at__gte=cooldown_limit
        ).exists()

        if recent_alert:
            raise serializers.ValidationError(
                "Emergency alert triggered too recently. Please wait at least 60 seconds before creating a new alert."
            )

        return attrs
