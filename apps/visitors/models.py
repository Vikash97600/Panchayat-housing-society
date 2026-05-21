from django.db import models
from django.conf import settings
from apps.accounts.models import Society

class Visitor(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending Approval'),
        ('approved', 'Approved'),
        ('denied', 'Denied'),
        ('entered', 'Entered'),
        ('exited', 'Exited'),
    ]

    society = models.ForeignKey(Society, on_delete=models.CASCADE, related_name='visitors')
    name = models.CharField(max_length=255)
    phone = models.CharField(max_length=15)
    wing = models.CharField(max_length=10)
    flat_no = models.CharField(max_length=20)
    purpose = models.CharField(max_length=255)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    
    resident = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='visitor_requests'
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='logged_visitors'
    )
    
    entry_time = models.DateTimeField(null=True, blank=True)
    exit_time = models.DateTimeField(null=True, blank=True)
    
    # Pre-approval logic
    passcode = models.CharField(max_length=10, null=True, blank=True, db_index=True)
    is_pre_approved = models.BooleanField(default=False)
    
    # Visitor photo (Base64 string)
    photo = models.TextField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'visitors'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['society', 'status']),
            models.Index(fields=['society', 'passcode']),
        ]

    def __str__(self):
        return f"{self.name} -> Flat {self.wing}-{self.flat_no} ({self.status})"
