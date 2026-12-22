from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
import json
import logging

from .models import EmergencyAlert
from .serializers import EmergencyAlertSerializer

logger = logging.getLogger(__name__)


class AlertConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for real-time emergency alerts.
    
    Handles subscribing to society-isolated alert channels
    and broadcasting trigger/cancellation/resolution updates.
    """

    async def connect(self):
        self.user = self.scope.get('user')

        if not self.user or not self.user.is_authenticated:
            logger.warning("[ALERTS-WS] Unauthenticated user connection request rejected")
            await self.close(code=4001)
            return

        self.society_id = self.user.society_id
        self.group_name = f"society_{self.society_id}_alerts"

        # Join the society alert channel group
        await self.channel_layer.group_add(
            self.group_name,
            self.channel_name
        )

        await self.accept(subprotocol=self.scope.get('auth_protocol'))
        logger.info(f"[ALERTS-WS] User {self.user.id} ({self.user.role}) connected to alerts group: {self.group_name}")

        # Send initial active alerts list
        active_alerts = await self.get_active_alerts()
        await self.send(text_data=json.dumps({
            'type': 'initial_alerts',
            'alerts': active_alerts
        }))

    async def disconnect(self, close_code):
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(
                self.group_name,
                self.channel_name
            )
            logger.info(f"[ALERTS-WS] User {self.user.id} disconnected from alerts group: {self.group_name}")

    async def receive(self, text_data):
        # We process writes via REST API to ensure clean validation/transactions.
        # But we can allow a simple ping/pong or ignore client sends.
        pass

    async def alert_broadcast(self, event):
        """
        Invoked when another layer sends a message to the group.
        Relays the event payload directly to the client socket.
        """
        await self.send(text_data=json.dumps(event['payload']))

    @database_sync_to_async
    def get_active_alerts(self):
        """Fetch active emergency alerts for the user's society sorted by priority + timestamp."""
        try:
            alerts = EmergencyAlert.objects.filter(
                society_id=self.society_id,
                status='active'
            ).order_by('priority', '-created_at')
            return EmergencyAlertSerializer(alerts, many=True).data
        except Exception as e:
            logger.error(f"[ALERTS-WS] Error fetching initial alerts: {str(e)}")
            return []


def broadcast_alert_event(society_id, action_type, alert_data):
    """
    Helper function to broadcast alert events to the society group.
    action_type: 'triggered' | 'cancelled' | 'resolved'
    """
    channel_layer = get_channel_layer()
    if not channel_layer:
        raise RuntimeError("Channel layer is not configured")

    payload = {
        'type': 'alert_broadcast',
        'payload': {
            'action': action_type,
            'alert': alert_data
        }
    }

    async_to_sync(channel_layer.group_send)(
        f"society_{society_id}_alerts",
        payload
    )
    logger.info(f"[ALERTS-BROADCAST] Broadcasted emergency action '{action_type}' for society {society_id}")
