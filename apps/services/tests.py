from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from apps.accounts.models import CustomUser, Society
from apps.services.models import Service, ServiceSlot, Booking
import datetime
from django.utils import timezone


class ServiceBookingCalendarTests(APITestCase):
    def setUp(self):
        self.society = Society.objects.create(name="Test Society", address="Test Address", total_flats=10)
        self.admin = CustomUser.objects.create_user(
            email="admin@panchayat.com",
            username="admin_user",
            password="testpassword",
            role='admin',
            society=self.society
        )
        self.resident1 = CustomUser.objects.create_user(
            email="resident1@panchayat.com",
            username="resident1",
            password="testpassword",
            role='resident',
            society=self.society,
            flat_no="101",
            wing="A"
        )
        self.resident2 = CustomUser.objects.create_user(
            email="resident2@panchayat.com",
            username="resident2",
            password="testpassword",
            role='resident',
            society=self.society,
            flat_no="102",
            wing="A"
        )
        
        # Create a Service
        self.service = Service.objects.create(
            society=self.society,
            name="Plumber Service",
            description="Fix leaky pipes and faucets",
            vendor_name="Ramesh Kumar",
            vendor_phone="9876543210",
            price_per_slot=250.00,
            is_active=True,
            created_by=self.admin
        )
        
        # Create a ServiceSlot
        self.slot = ServiceSlot.objects.create(
            service=self.service,
            slot_date=datetime.date.today(),
            start_time="10:00",
            end_time="11:00",
            is_available=True
        )

    def test_successful_booking(self):
        """Test booking a slot successfully updates slot state and booking fields."""
        self.client.force_authenticate(user=self.resident1)
        url = reverse('booking-list-create')
        
        data = {
            'slot': self.slot.id,
            'notes': 'Kitchen sink pipe repair'
        }
        
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        # Refresh slot from DB
        self.slot.refresh_from_db()
        self.assertTrue(self.slot.is_booked)
        self.assertFalse(self.slot.is_available)
        self.assertEqual(self.slot.booked_by, self.resident1)
        self.assertEqual(self.slot.service_type, "Plumber Service")
        self.assertIsNotNone(self.slot.linked_booking)

    def test_prevent_double_booking(self):
        """Test that booking an already booked slot results in a validation error."""
        # Resident 1 bookings
        self.client.force_authenticate(user=self.resident1)
        url = reverse('booking-list-create')
        data = {'slot': self.slot.id, 'notes': 'Resident 1 notes'}
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        # Resident 2 attempts to book the same slot
        self.client.force_authenticate(user=self.resident2)
        response2 = self.client.post(url, data)
        self.assertEqual(response2.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("This slot has already been booked", str(response2.data))

    def test_booking_cancellation(self):
        """Test that cancelling a booking frees the slot for others."""
        self.client.force_authenticate(user=self.resident1)
        url_create = reverse('booking-list-create')
        data = {'slot': self.slot.id, 'notes': 'Test notes'}
        
        response = self.client.post(url_create, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        booking_id = response.data['id']
        
        # Cancel the booking
        url_cancel = reverse('booking-cancel', kwargs={'pk': booking_id})
        response_cancel = self.client.put(url_cancel)
        self.assertEqual(response_cancel.status_code, status.HTTP_200_OK)
        
        # Verify slot is freed
        self.slot.refresh_from_db()
        self.assertFalse(self.slot.is_booked)
        self.assertTrue(self.slot.is_available)
        self.assertEqual(self.slot.booked_by, None)
        self.assertEqual(self.slot.linked_booking, None)

    def test_legacy_booking_compatibility(self):
        """Test that legacy bookings without slots are supported and do not crash serializers."""
        booking = Booking.objects.create(
            resident=self.resident1,
            slot=None,
            status='confirmed',
            notes="Legacy booking"
        )
        
        self.client.force_authenticate(user=self.resident1)
        url = reverse('booking-detail', kwargs={'pk': booking.pk})
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['service_name'], 'N/A')
        self.assertIsNone(response.data['slot'])
        self.assertIsNone(response.data['slot_detail'])

    def test_cancelled_history_cannot_release_another_booking(self):
        url = reverse('booking-list-create')
        self.client.force_authenticate(self.resident1)
        old = self.client.post(url, {'slot': self.slot.pk}).data['id']
        detail = reverse('booking-detail', args=[old])
        self.assertEqual(self.client.patch(detail, {'status': 'cancelled'}).status_code, 200)
        self.client.force_authenticate(self.resident2)
        current = self.client.post(url, {'slot': self.slot.pk}).data['id']
        self.client.force_authenticate(self.resident1)
        self.assertEqual(self.client.patch(detail, {'notes': 'History'}).status_code, 200)
        self.assertEqual(self.client.patch(detail, {'status': 'confirmed'}).status_code, 400)
        self.slot.refresh_from_db()
        self.assertEqual(self.slot.linked_booking_id, current)
        self.assertTrue(self.slot.is_booked)
        self.assertFalse(self.slot.is_available)
        self.assertEqual(self.client.post(url, {'slot': self.slot.pk}).status_code, 400)
        self.client.force_authenticate(self.admin)
        listing = self.client.get(url).data['results']
        self.assertEqual({r['resident_name'] for r in listing}, {'resident1', 'resident2'})
        current_detail = reverse('booking-detail', args=[current])
        self.assertEqual(self.client.get(current_detail).data['resident_name'], 'resident2')
        for state in ('informed', 'completed'):
            self.assertEqual(self.client.patch(current_detail, {'status': state}).status_code, 200)
        self.assertEqual(self.client.put(reverse('booking-cancel', args=[current])).status_code, 400)
