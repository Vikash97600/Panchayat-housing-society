from channels.testing import WebsocketCommunicator
from django.test import TransactionTestCase
from rest_framework_simplejwt.tokens import AccessToken

from apps.accounts.models import CustomUser, Society
from apps.chat.models import ChatRoom
from panchayat.asgi import application


class ChatSocketTests(TransactionTestCase):
    def setUp(self):
        society = Society.objects.create(name='Test', address='Test', total_flats=3)

        def member(name, role='resident', approved=True):
            return CustomUser.objects.create_user(
                username=name, email=f'{name}@example.org', role=role,
                society=society, is_approved=approved,
            )

        self.resident = member('resident')
        self.committee = member('committee', 'committee')
        self.other = member('other')
        self.pending = member('pending', approved=False)
        self.room = ChatRoom.objects.create(resident=self.resident, committee=self.committee)

    def socket(self, user=None, origin=b'https://localhost'):
        return WebsocketCommunicator(
            application, f'/ws/chat/{self.room.pk}/',
            headers=[(b'origin', origin)],
            subprotocols=['panchayat.jwt', str(AccessToken.for_user(user))] if user else [],
        )

    async def test_rejects_missing_auth_unapproved_nonparticipant_and_wrong_origin(self):
        for socket in (self.socket(), self.socket(self.pending), self.socket(self.other),
                       self.socket(self.resident, b'https://untrusted.example.org')):
            connected, _ = await socket.connect()
            self.assertFalse(connected)
            await socket.disconnect()

    async def test_two_participants_exchange_message_without_echoing_jwt(self):
        sender, recipient = self.socket(self.resident), self.socket(self.committee)
        for socket in (sender, recipient):
            self.assertEqual(await socket.connect(), (True, 'panchayat.jwt'))
            self.assertEqual((await socket.receive_json_from())['type'], 'chat_history')
        await sender.send_json_to({'type': 'chat_message', 'content': 'Hello'})
        for socket in (sender, recipient):
            event = await socket.receive_json_from()
            while event['type'] == 'user_online_status':
                event = await socket.receive_json_from()
            self.assertEqual(event['type'], 'chat_message')
            self.assertEqual(event['message']['content'], 'Hello')
            self.assertEqual(event['message']['is_me'], socket is sender)
            self.assertEqual(event['message']['can_delete'], socket is sender)
        await sender.disconnect()
        await recipient.disconnect()
