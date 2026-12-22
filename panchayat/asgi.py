import os
from urllib.parse import parse_qs

from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.security.websocket import AllowedHostsOriginValidator
from channels.db import database_sync_to_async

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'panchayat.settings')

django_asgi_app = get_asgi_application()

from apps.chat.routing import websocket_urlpatterns as chat_websocket_urlpatterns
from apps.alerts.routing import websocket_urlpatterns as alerts_websocket_urlpatterns

combined_websocket_urlpatterns = chat_websocket_urlpatterns + alerts_websocket_urlpatterns


from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication


class JWTAuthMiddleware:
    """Authenticate before joining any room. Never echo the credential."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        protocols = scope.get('subprotocols', [])
        token = None
        protocol = None
        if len(protocols) == 2 and protocols[0] == 'panchayat.jwt':
            protocol, token = protocols
        elif not protocols and scope['path'].lstrip('/') == 'ws/alerts/':
            # Older dashboard bundles still send alert JWTs in the query.
            params = parse_qs(scope.get('query_string', b'').decode(errors='replace'))
            token = params.get('token', [None])[0]

        if token:
            auth = JWTAuthentication()
            try:
                validated = auth.get_validated_token(token)
                user = await database_sync_to_async(auth.get_user)(validated)
            except AuthenticationFailed:
                pass
            else:
                if user.is_approved and user.society_id:
                    return await self.app(
                        dict(scope, user=user, auth_protocol=protocol), receive, send
                    )

        await send({'type': 'websocket.close', 'code': 4001})


application = ProtocolTypeRouter({
    'http': django_asgi_app,
    'websocket': AllowedHostsOriginValidator(
        JWTAuthMiddleware(URLRouter(combined_websocket_urlpatterns))
    ),
})
