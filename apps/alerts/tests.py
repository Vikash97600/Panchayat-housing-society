from unittest.mock import patch
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from django.utils import timezone
from datetime import timedelta
from apps.accounts.models import CustomUser, Society
from apps.alerts.models import EmergencyAlert
from apps.visitors.models import Visitor


class EmergencyAlertTests(APITestCase):
    def setUp(self):
        # Create Society A and Society B
        self.society_a = Society.objects.create(name="Society A", address="Address A", total_flats=50)
        self.society_b = Society.objects.create(name="Society B", address="Address B", total_flats=50)

        # Users for Society A
        self.resident_a1 = CustomUser.objects.create_user(
            email="resident_a1@test.com", username="resident_a1", password="password123",
            role='resident', society=self.society_a, flat_no="101", wing="A", first_name="Aman", last_name="Sharma"
        )
        self.resident_a2 = CustomUser.objects.create_user(
            email="resident_a2@test.com", username="resident_a2", password="password123",
            role='resident', society=self.society_a, flat_no="102", wing="A", first_name="Vijay", last_name="Patel"
        )
        self.committee_a = CustomUser.objects.create_user(
            email="committee_a@test.com", username="committee_a", password="password123",
            role='secretary', society=self.society_a, first_name="Secretary", last_name="A"
        )
        self.guard_a = CustomUser.objects.create_user(
            email="guard_a@test.com", username="guard_a", password="password123",
            role='guard', society=self.society_a, first_name="Guard", last_name="A"
        )

        # Users for Society B
        self.resident_b = CustomUser.objects.create_user(
            email="resident_b@test.com", username="resident_b", password="password123",
            role='resident', society=self.society_b, flat_no="201", wing="B", first_name="Bipin", last_name="Joshi"
        )
        self.committee_b = CustomUser.objects.create_user(
            email="committee_b@test.com", username="committee_b", password="password123",
            role='treasurer', society=self.society_b, first_name="Treasurer", last_name="B"
        )
        self.guard_b = CustomUser.objects.create_user(
            email="guard_b@test.com", username="guard_b", password="password123",
            role='guard', society=self.society_b, first_name="Guard", last_name="B"
        )

    @patch('apps.alerts.views.broadcast_alert_event', side_effect=RuntimeError('offline'))
    def test_saved_alert_survives_failed_delivery(self, broadcast):
        self.client.force_authenticate(self.resident_a1)
        url = reverse('alert-list-create')
        result = self.client.post(url, {'alert_type': 'fire'})
        self.assertEqual(result.status_code, 201)
        self.assertTrue(result.data['success'])
        self.assertEqual(result.data['broadcast'], 'failed')
        self.assertEqual(broadcast.call_count, 2)
        self.assertEqual(self.client.get(url).data['data'][0]['id'], result.data['data']['id'])
        cancelled = self.client.post(reverse('alert-cancel', args=[result.data['id']]))
        self.assertEqual(cancelled.data['broadcast'], 'failed')
        self.assertEqual(self.client.get(url).data['data'], [])

    @patch('apps.alerts.views.broadcast_alert_event', side_effect=[RuntimeError('retry'), None])
    def test_broadcast_retries_once(self, broadcast):
        self.client.force_authenticate(self.resident_a1)
        result = self.client.post(reverse('alert-list-create'), {'alert_type': 'fire'})
        self.assertEqual(result.data['broadcast'], 'queued')
        self.assertEqual(broadcast.call_count, 2)
        self.assertEqual(EmergencyAlert.objects.count(), 1)

    def test_resident_trigger_alert_success(self):
        """Verify resident can trigger an emergency alert with auto-filled fields."""
        self.client.force_authenticate(user=self.resident_a1)
        url = reverse('alert-list-create')
        data = {
            'alert_type': 'fire'
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        # Check database entry
        alert = EmergencyAlert.objects.get(user=self.resident_a1)
        self.assertEqual(alert.alert_type, 'fire')
        self.assertEqual(alert.priority, 1)  # Fire priority is 1
        self.assertEqual(alert.location, "Wing A, Flat 101")
        self.assertEqual(alert.status, 'active')
        self.assertEqual(alert.society, self.society_a)

    def test_resident_trigger_alert_cooldown(self):
        """Verify resident is blocked from triggering an alert within 60s cooldown window."""
        self.client.force_authenticate(user=self.resident_a1)
        url = reverse('alert-list-create')
        
        # Trigger first alert
        response1 = self.client.post(url, {'alert_type': 'medical'})
        self.assertEqual(response1.status_code, status.HTTP_201_CREATED)
        
        # Trigger second alert immediately (within cooldown)
        response2 = self.client.post(url, {'alert_type': 'theft'})
        self.assertEqual(response2.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("triggered too recently", response2.data['non_field_errors'][0])

        # Move the first alert's timestamp back by 61 seconds
        first_alert = EmergencyAlert.objects.get(user=self.resident_a1)
        EmergencyAlert.objects.filter(pk=first_alert.pk).update(created_at=timezone.now() - timedelta(seconds=61))

        # Trigger second alert again (after cooldown)
        response3 = self.client.post(url, {'alert_type': 'theft'})
        self.assertEqual(response3.status_code, status.HTTP_201_CREATED)

    def test_resident_cancel_alert_success(self):
        """Verify resident can cancel their own alert within 10 seconds."""
        self.client.force_authenticate(user=self.resident_a1)
        # Create alert
        alert = EmergencyAlert.objects.create(
            user=self.resident_a1, society=self.society_a, alert_type='medical', status='active'
        )
        
        url = reverse('alert-cancel', kwargs={'pk': alert.pk})
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['success'])
        
        alert.refresh_from_db()
        self.assertEqual(alert.status, 'resolved')
        self.assertEqual(alert.resolved_by, self.resident_a1)
        self.assertIsNotNone(alert.resolved_at)

    def test_resident_cancel_alert_timeout(self):
        """Verify resident cannot cancel their own alert after 10 seconds."""
        self.client.force_authenticate(user=self.resident_a1)
        # Create alert
        alert = EmergencyAlert.objects.create(
            user=self.resident_a1, society=self.society_a, alert_type='theft', status='active'
        )
        
        # Modify created_at to be 11 seconds ago
        EmergencyAlert.objects.filter(pk=alert.pk).update(created_at=timezone.now() - timedelta(seconds=11))

        url = reverse('alert-cancel', kwargs={'pk': alert.pk})
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data['success'])
        self.assertIn("Cancellation window expired", response.data['message'])

        alert.refresh_from_db()
        self.assertEqual(alert.status, 'active')

    def test_unauthorized_cancellation(self):
        """Verify a resident cannot cancel another resident's alert."""
        # Resident A1 triggers alert
        alert = EmergencyAlert.objects.create(
            user=self.resident_a1, society=self.society_a, alert_type='fire', status='active'
        )
        
        # Resident A2 attempts to cancel A1's alert
        self.client.force_authenticate(user=self.resident_a2)
        url = reverse('alert-cancel', kwargs={'pk': alert.pk})
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        
        alert.refresh_from_db()
        self.assertEqual(alert.status, 'active')

    def test_resolve_alert_authorization(self):
        """Verify committee members and guards can resolve alerts, but residents cannot."""
        alert = EmergencyAlert.objects.create(
            user=self.resident_a1, society=self.society_a, alert_type='fire', status='active'
        )
        url = reverse('alert-resolve', kwargs={'pk': alert.pk})

        # Resident A2 attempts to resolve (should fail)
        self.client.force_authenticate(user=self.resident_a2)
        response1 = self.client.post(url)
        self.assertEqual(response1.status_code, status.HTTP_403_FORBIDDEN)

        # Guard A attempts to resolve (should succeed)
        self.client.force_authenticate(user=self.guard_a)
        response2 = self.client.post(url)
        self.assertEqual(response2.status_code, status.HTTP_200_OK)
        
        alert.refresh_from_db()
        self.assertEqual(alert.status, 'resolved')
        self.assertEqual(alert.resolved_by, self.guard_a)

        # Re-activate alert
        alert.status = 'active'
        alert.save()

        # Committee member attempts to resolve (should succeed)
        self.client.force_authenticate(user=self.committee_a)
        response3 = self.client.post(url)
        self.assertEqual(response3.status_code, status.HTTP_200_OK)
        
        alert.refresh_from_db()
        self.assertEqual(alert.status, 'resolved')
        self.assertEqual(alert.resolved_by, self.committee_a)

    def test_society_isolation_alerts_list(self):
        """Verify alerts in Society A are not visible to members of Society B."""
        # Create active alert in Society A
        alert_a = EmergencyAlert.objects.create(
            user=self.resident_a1, society=self.society_a, alert_type='fire', status='active'
        )
        # Create active alert in Society B
        alert_b = EmergencyAlert.objects.create(
            user=self.resident_b, society=self.society_b, alert_type='medical', status='active'
        )

        # Authenticate User in Society A
        self.client.force_authenticate(user=self.resident_a2)
        url = reverse('alert-list-create')
        response_a = self.client.get(url)
        self.assertEqual(response_a.status_code, status.HTTP_200_OK)
        alert_ids_a = [item['id'] for item in response_a.data['data']]
        self.assertIn(alert_a.pk, alert_ids_a)
        self.assertNotIn(alert_b.pk, alert_ids_a)

        # Authenticate User in Society B
        self.client.force_authenticate(user=self.resident_b)
        response_b = self.client.get(url)
        self.assertEqual(response_b.status_code, status.HTTP_200_OK)
        alert_ids_b = [item['id'] for item in response_b.data['data']]
        self.assertIn(alert_b.pk, alert_ids_b)
        self.assertNotIn(alert_a.pk, alert_ids_b)

    def test_visitor_lockout_during_emergency(self):
        """Verify visitor entry actions are blocked during active emergency, but check-out is allowed."""
        # Create visitor in Society A (pre-existing)
        visitor = Visitor.objects.create(
            name="Aunt Jane", phone="9876543210", purpose="Guest",
            society=self.society_a, resident=self.resident_a1,
            is_pre_approved=True, passcode="123456", status="approved"
        )

        # Setup an active emergency in Society A
        alert = EmergencyAlert.objects.create(
            user=self.resident_a1, society=self.society_a, alert_type='fire', status='active'
        )

        # 1. Test visitor registration is blocked (as Guard A)
        self.client.force_authenticate(user=self.guard_a)
        url_register = reverse('visitor-list-create')
        register_data = {
            'name': 'Delivery Person',
            'phone': '9998887776',
            'purpose': 'Delivery',
            'flat_no': '101',
            'wing': 'A'
        }
        response_register = self.client.post(url_register, register_data)
        self.assertEqual(response_register.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response_register.data['message'], "Emergency Active — Entry Restricted")

        # 2. Test passcode verification is blocked (as Guard A)
        url_verify = reverse('visitor-verify-passcode')
        response_verify = self.client.post(url_verify, {'passcode': '123456'})
        self.assertEqual(response_verify.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response_verify.data['message'], "Emergency Active — Entry Restricted")

        # 3. Test visitor check-in is blocked (as Guard A)
        url_checkin = reverse('visitor-check-in', kwargs={'pk': visitor.pk})
        response_checkin = self.client.post(url_checkin)
        self.assertEqual(response_checkin.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response_checkin.data['message'], "Emergency Active — Entry Restricted")

        # 4. Test visitor check-out is STILL ALLOWED
        # Let's change visitor status to 'entered' in DB to test check-out
        visitor.status = 'entered'
        visitor.save()
        url_checkout = reverse('visitor-check-out', kwargs={'pk': visitor.pk})
        response_checkout = self.client.post(url_checkout)
        self.assertEqual(response_checkout.status_code, status.HTTP_200_OK)
        self.assertTrue(response_checkout.data['success'])
        
        visitor.refresh_from_db()
        self.assertEqual(visitor.status, 'exited')

    def test_emergency_visitor_isolation_across_societies(self):
        """Verify active emergency in Society A does NOT lock out visitor entry in Society B."""
        # Create visitor in Society B
        visitor_b = Visitor.objects.create(
            name="Courier B", phone="9112223334", purpose="Delivery",
            society=self.society_b, resident=self.resident_b,
            is_pre_approved=True, passcode="654321", status="approved"
        )

        # Setup an active emergency in Society A (Society B has no active emergency)
        EmergencyAlert.objects.create(
            user=self.resident_a1, society=self.society_a, alert_type='fire', status='active'
        )

        # 1. Test visitor registration is allowed in Society B
        self.client.force_authenticate(user=self.guard_b)
        url_register = reverse('visitor-list-create')
        register_data = {
            'name': 'Delivery Person B',
            'phone': '9998887776',
            'purpose': 'Delivery',
            'flat_no': '201',
            'wing': 'B'
        }
        response_register = self.client.post(url_register, register_data)
        self.assertEqual(response_register.status_code, status.HTTP_201_CREATED)

        # 2. Test passcode verification is allowed in Society B
        url_verify = reverse('visitor-verify-passcode')
        response_verify = self.client.post(url_verify, {'passcode': '654321'})
        self.assertEqual(response_verify.status_code, status.HTTP_200_OK)

        # 3. Test visitor check-in is allowed in Society B
        url_checkin = reverse('visitor-check-in', kwargs={'pk': visitor_b.pk})
        response_checkin = self.client.post(url_checkin)
        self.assertEqual(response_checkin.status_code, status.HTTP_200_OK)
        
        visitor_b.refresh_from_db()
        self.assertEqual(visitor_b.status, 'entered')


from django.test import TransactionTestCase
from channels.testing import WebsocketCommunicator
from panchayat.asgi import application
from rest_framework_simplejwt.tokens import RefreshToken

class AlertWebSocketTests(TransactionTestCase):
    def setUp(self):
        self.origin = [(b"origin", b"http://localhost")]
        self.society_a = Society.objects.create(name="Society A", address="Address A", total_flats=50)

        # User for Society A
        self.resident_a1 = CustomUser.objects.create_user(
            email="resident_a1@test.com", username="resident_a1", password="password123",
            role='resident', is_approved=True, society=self.society_a, flat_no="101", wing="A", first_name="Aman", last_name="Sharma"
        )

    async def test_websocket_connection_with_valid_token(self):
        token = str(RefreshToken.for_user(self.resident_a1).access_token)
        communicator = WebsocketCommunicator(application, "/ws/alerts/", headers=self.origin, subprotocols=["panchayat.jwt", token])
        connected, subprotocol = await communicator.connect()
        self.assertTrue(connected)
        self.assertEqual(subprotocol, "panchayat.jwt")
        
        # Verify initial alerts message
        response = await communicator.receive_json_from()
        self.assertEqual(response['type'], 'initial_alerts')
        self.assertEqual(len(response['alerts']), 0)
        
        await communicator.disconnect()

    async def test_websocket_connection_with_invalid_token(self):
        communicator = WebsocketCommunicator(application, "/ws/alerts/?token=invalidtoken", headers=self.origin)
        connected, subprotocol = await communicator.connect()
        self.assertFalse(connected)

    async def test_websocket_connection_without_token(self):
        communicator = WebsocketCommunicator(application, "/ws/alerts/", headers=self.origin)
        connected, subprotocol = await communicator.connect()
        self.assertFalse(connected)

