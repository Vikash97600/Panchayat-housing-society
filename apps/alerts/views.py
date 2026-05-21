from rest_framework import generics, permissions, status
from rest_framework.response import Response
from django.utils import timezone
from django.shortcuts import get_object_or_404
import datetime

from .models import EmergencyAlert
from .serializers import EmergencyAlertSerializer
from .consumers import broadcast_alert_event


class AlertListCreateView(generics.ListCreateAPIView):
    """
    POST: Trigger a new emergency alert.
    GET: List all active alerts in the user's society (sorted by priority + timestamp).
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = EmergencyAlertSerializer

    def get_queryset(self):
        user = self.request.user
        return EmergencyAlert.objects.filter(
            society=user.society,
            status='active'
        ).order_by('priority', '-created_at')

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)
        return Response({
            'success': True,
            'data': serializer.data,
            'message': ''
        })

    def perform_create(self, serializer):
        user = self.request.user
        alert = serializer.save(
            user=user,
            society=user.society,
            status='active'
        )
        
        # Broadcast the alert to the socket group
        try:
            alert_data = EmergencyAlertSerializer(alert).data
            broadcast_alert_event(user.society.id, 'triggered', alert_data)
        except Exception as e:
            # Prevent failure to broadcast from blocking creation
            pass


class AlertCancelView(generics.GenericAPIView):
    """
    POST: Cancel an alert within 10 seconds of triggering.
    Only the triggering resident can cancel it.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        user = request.user
        alert = get_object_or_404(EmergencyAlert, id=pk, society=user.society)

        if alert.user != user:
            return Response({
                'success': False,
                'message': 'You can only cancel your own emergency alerts.'
            }, status=status.HTTP_403_FORBIDDEN)

        if alert.status != 'active':
            return Response({
                'success': False,
                'message': 'This alert is already resolved or inactive.'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Check if 10 seconds has passed
        time_elapsed = (timezone.now() - alert.created_at).total_seconds()
        if time_elapsed > 10.0:
            return Response({
                'success': False,
                'message': 'Cancellation window expired (10s limit). Only Security Guards or Committee members can resolve this now.'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Mark as cancelled (resolved by user)
        alert.status = 'resolved'
        alert.resolved_at = timezone.now()
        alert.resolved_by = user
        alert.save(update_fields=['status', 'resolved_at', 'resolved_by'])

        # Broadcast cancellation
        try:
            alert_data = EmergencyAlertSerializer(alert).data
            broadcast_alert_event(user.society.id, 'cancelled', alert_data)
        except Exception:
            pass

        return Response({
            'success': True,
            'message': 'Emergency alert cancelled successfully.',
            'data': EmergencyAlertSerializer(alert).data
        })


class AlertResolveView(generics.GenericAPIView):
    """
    POST: Resolve an active alert.
    Only Security Guards and Committee members can resolve alerts.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        user = request.user
        if user.role not in ['guard', 'secretary', 'treasurer', 'committee']:
            return Response({
                'success': False,
                'message': 'Only Security Guards and Committee members are authorized to resolve alerts.'
            }, status=status.HTTP_403_FORBIDDEN)

        alert = get_object_or_404(EmergencyAlert, id=pk, society=user.society)

        if alert.status != 'active':
            return Response({
                'success': False,
                'message': 'This alert is already resolved.'
            }, status=status.HTTP_400_BAD_REQUEST)

        alert.status = 'resolved'
        alert.resolved_at = timezone.now()
        alert.resolved_by = user
        alert.save(update_fields=['status', 'resolved_at', 'resolved_by'])

        # Broadcast resolution
        try:
            alert_data = EmergencyAlertSerializer(alert).data
            broadcast_alert_event(user.society.id, 'resolved', alert_data)
        except Exception:
            pass

        return Response({
            'success': True,
            'message': f"Emergency alert marked resolved by {user.get_full_name()}.",
            'data': EmergencyAlertSerializer(alert).data
        })
