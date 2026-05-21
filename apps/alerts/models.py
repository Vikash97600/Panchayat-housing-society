from django.db import models
from django.conf import settings
from django.utils import timezone


class EmergencyAlert(models.Model):
    ALERT_TYPE_CHOICES = [
        ('fire', 'Fire 🔥'),
        ('medical', 'Medical 🚑'),
        ('theft', 'Theft 🚨'),
    ]

    STATUS_CHOICES = [
        ('active', 'Active'),
        ('resolved', 'Resolved'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='emergency_alerts')
    society = models.ForeignKey('accounts.Society', on_delete=models.CASCADE, related_name='emergency_alerts')
    alert_type = models.CharField(max_length=20, choices=ALERT_TYPE_CHOICES)
    priority = models.IntegerField(editable=False) # 1=Fire (Highest), 2=Medical, 3=Theft (Lowest)
    location = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='resolved_alerts'
    )

    class Meta:
        db_table = 'emergency_alerts'
        ordering = ['priority', '-created_at']

    def save(self, *args, **kwargs):
        # Auto-derive priority
        if self.alert_type == 'fire':
            self.priority = 1
        elif self.alert_type == 'medical':
            self.priority = 2
        elif self.alert_type == 'theft':
            self.priority = 3
        else:
            self.priority = 4

        # Auto-fill location from user profile if not provided
        if not self.location and self.user:
            flat = getattr(self.user, 'flat_no', None)
            wing = getattr(self.user, 'wing', None)
            # Try to get from resident profile fallback
            if not flat or not wing:
                try:
                    if hasattr(self.user, 'resident_profile'):
                        flat = flat or self.user.resident_profile.flat_no
                        wing = wing or self.user.resident_profile.wing_no
                except Exception:
                    pass
            parts = []
            if wing:
                parts.append(f"Wing {wing}")
            if flat:
                parts.append(f"Flat {flat}")
            self.location = ", ".join(parts) if parts else "Unknown Location"

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.get_alert_type_display()} in {self.location} ({self.status})"
