from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from apps.accounts.models import CustomUser, Society
from apps.visitors.models import Visitor

class VisitorManagementTests(APITestCase):
    def setUp(self):
        # Create Society A and Society B
        self.society_a = Society.objects.create(name="Society A", address="Address A", total_flats=50)
        self.society_b = Society.objects.create(name="Society B", address="Address B", total_flats=50)

        # Users for Society A
        self.committee_a = CustomUser.objects.create_user(
            email="committee_a@test.com", username="committee_a", password="password123",
            role='secretary', society=self.society_a
        )
        self.resident_a = CustomUser.objects.create_user(
            email="resident_a@test.com", username="resident_a", password="password123",
            role='resident', society=self.society_a, flat_no="101", wing="A"
        )
        self.guard_a = CustomUser.objects.create_user(
            email="guard_a@test.com", username="guard_a", password="password123",
            role='guard', society=self.society_a
        )

        # Users for Society B
        self.committee_b = CustomUser.objects.create_user(
            email="committee_b@test.com", username="committee_b", password="password123",
            role='secretary', society=self.society_b
        )
        self.resident_b = CustomUser.objects.create_user(
            email="resident_b@test.com", username="resident_b", password="password123",
            role='resident', society=self.society_b, flat_no="202", wing="B"
        )
        self.guard_b = CustomUser.objects.create_user(
            email="guard_b@test.com", username="guard_b", password="password123",
            role='guard', society=self.society_b
        )

    def test_committee_create_guard(self):
        """Verify committee members can create guards under their society."""
        self.client.force_authenticate(user=self.committee_a)
        url = reverse('guard-list-create')
        data = {
            'name': 'New Guard A',
            'email': 'newguard@test.com',
            'phone': '1234567890',
            'password': 'password123',
            'confirm_password': 'password123'
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data['success'])
        
        # Verify guard is created under Society A
        guard_user = CustomUser.objects.get(email='newguard@test.com')
        self.assertEqual(guard_user.role, 'guard')
        self.assertEqual(guard_user.society, self.society_a)

    def test_prevent_non_committee_create_guard(self):
        """Residents cannot create guard accounts."""
        self.client.force_authenticate(user=self.resident_a)
        url = reverse('guard-list-create')
        data = {
            'name': 'Hack Guard',
            'email': 'hackguard@test.com',
            'phone': '1234567890',
            'password': 'password123',
            'confirm_password': 'password123'
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_guard_isolation_across_societies(self):
        """Committee A cannot view or delete guards of Society B."""
        # Create a guard in Society B
        guard_b_account = CustomUser.objects.create_user(
            email="guard_b_extra@test.com", username="guard_b_extra", password="password123",
            role='guard', society=self.society_b
        )

        self.client.force_authenticate(user=self.committee_a)
        # Attempt to delete guard B
        url = reverse('guard-delete', kwargs={'pk': guard_b_account.pk})
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_pre_approval_passcode_generation(self):
        """Residents can pre-approve a visitor, generating a 6-digit passcode."""
        self.client.force_authenticate(user=self.resident_a)
        url = reverse('visitor-list-create')
        data = {
            'name': 'Uncle John',
            'phone': '9876543210',
            'purpose': 'Guest'
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data['success'])
        
        # Verify the passcode is generated and is 6 digits
        passcode = response.data['data']['passcode']
        self.assertIsNotNone(passcode)
        self.assertEqual(len(str(passcode)), 6)
        
        visitor = Visitor.objects.get(pk=response.data['data']['id'])
        self.assertTrue(visitor.is_pre_approved)
        self.assertEqual(visitor.status, 'approved')

    def test_pre_approved_entry(self):
        """Guard can check in a pre-approved visitor using the passcode."""
        # Pre-approve guest as Resident A
        visitor = Visitor.objects.create(
            name="Aunt Sally", phone="9876543210", purpose="Guest",
            society=self.society_a, resident=self.resident_a,
            is_pre_approved=True, passcode="123456", status="approved"
        )

        # Authenticate Guard A
        self.client.force_authenticate(user=self.guard_a)
        
        # Verify passcode
        url_verify = reverse('visitor-verify-passcode')
        response_v = self.client.post(url_verify, {'passcode': '123456'})
        self.assertEqual(response_v.status_code, status.HTTP_200_OK)
        
        # Check in
        url = reverse('visitor-check-in', kwargs={'pk': visitor.id})
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['success'])
        
        visitor.refresh_from_db()
        self.assertEqual(visitor.status, 'entered')
        self.assertIsNotNone(visitor.entry_time)

    def test_ad_hoc_visitor_resident_approval_flow(self):
        """Guard registers ad-hoc visitor -> Resident approves -> Guard checks-in."""
        # Step 1: Guard logs visitor
        self.client.force_authenticate(user=self.guard_a)
        url_create = reverse('visitor-list-create')
        data = {
            'name': 'Delivery Boy',
            'phone': '9998887776',
            'purpose': 'Delivery',
            'flat_no': '101',
            'wing': 'A'
        }
        response = self.client.post(url_create, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        visitor_id = response.data['data']['id']
        
        visitor = Visitor.objects.get(pk=visitor_id)
        self.assertEqual(visitor.status, 'pending')

        # Step 2: Resident A approves the visitor
        self.client.force_authenticate(user=self.resident_a)
        url_approve = reverse('visitor-approve', kwargs={'pk': visitor_id})
        response_app = self.client.post(url_approve, {'action': 'approve'})
        self.assertEqual(response_app.status_code, status.HTTP_200_OK)
        
        visitor.refresh_from_db()
        self.assertEqual(visitor.status, 'approved')

        # Step 3: Guard checks-in approved visitor
        self.client.force_authenticate(user=self.guard_a)
        url_checkin = reverse('visitor-check-in', kwargs={'pk': visitor_id})
        response_ci = self.client.post(url_checkin)
        self.assertEqual(response_ci.status_code, status.HTTP_200_OK)
        
        visitor.refresh_from_db()
        self.assertEqual(visitor.status, 'entered')

    def test_multi_society_visitor_isolation(self):
        """Residents / guards cannot view or modify visitor data from other societies."""
        # Create visitor under Society A
        visitor_a = Visitor.objects.create(
            name="Visitor A", phone="1112223334", purpose="Delivery",
            society=self.society_a, resident=self.resident_a, status="pending"
        )

        # Resident B attempts to approve Visitor A
        self.client.force_authenticate(user=self.resident_b)
        url_approve = reverse('visitor-approve', kwargs={'pk': visitor_a.pk})
        response_app = self.client.post(url_approve, {'action': 'approve'})
        self.assertEqual(response_app.status_code, status.HTTP_404_NOT_FOUND)

        # Guard B attempts to fetch or check-in Visitor A
        self.client.force_authenticate(user=self.guard_b)
        url_checkin = reverse('visitor-check-in', kwargs={'pk': visitor_a.pk})
        response_ci = self.client.post(url_checkin)
        self.assertEqual(response_ci.status_code, status.HTTP_404_NOT_FOUND)
