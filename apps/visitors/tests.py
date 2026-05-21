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
        url = reverse('guard-detail-update-delete', kwargs={'pk': guard_b_account.pk})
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

    def test_logs_filtering(self):
        """Test filtering by name, date, and month."""
        from django.utils import timezone
        import datetime
        
        # Create a visitor with specific date
        v1 = Visitor.objects.create(
            name="Alice Smith", phone="1234567890", purpose="Meeting",
            society=self.society_a, resident=self.resident_a, status="entered"
        )
        # We manually change the created_at using update
        Visitor.objects.filter(pk=v1.pk).update(created_at=datetime.datetime(2025, 4, 15, tzinfo=datetime.timezone.utc))

        self.client.force_authenticate(user=self.committee_a)
        
        # Filter by name
        url = reverse('visitor-list-create')
        response = self.client.get(url, {'name': 'Alice'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['data']), 1)
        self.assertEqual(response.data['data'][0]['name'], "Alice Smith")

        # Filter by date
        response_date = self.client.get(url, {'date': '2025-04-15'})
        self.assertEqual(response_date.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response_date.data['data']), 1)

        # Filter by month
        response_month = self.client.get(url, {'month': '2025-04'})
        self.assertEqual(response_month.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response_month.data['data']), 1)

    def test_delete_old_logs(self):
        """Test deleting logs older than a month."""
        from django.utils import timezone
        import datetime
        
        # Create a visitor older than 30 days
        v1 = Visitor.objects.create(
            name="Old Guest", phone="1234567890", purpose="Meeting",
            society=self.society_a, resident=self.resident_a, status="exited"
        )
        Visitor.objects.filter(pk=v1.pk).update(created_at=timezone.now() - datetime.timedelta(days=32))

        # Create a new visitor (recent)
        v2 = Visitor.objects.create(
            name="Recent Guest", phone="1234567890", purpose="Meeting",
            society=self.society_a, resident=self.resident_a, status="entered"
        )

        self.client.force_authenticate(user=self.committee_a)
        url = reverse('visitor-delete-old')
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['success'])

        # Verify old visitor is deleted, recent one remains
        self.assertFalse(Visitor.objects.filter(pk=v1.pk).exists())
        self.assertTrue(Visitor.objects.filter(pk=v2.pk).exists())

    def test_export_visitor_logs(self):
        """Test exporting logs to CSV."""
        from django.utils import timezone
        import datetime
        
        # Create a visitor for a specific date
        v1 = Visitor.objects.create(
            name="Export Guest", phone="1234567890", purpose="Meeting",
            society=self.society_a, resident=self.resident_a, status="entered"
        )
        target_date_str = timezone.now().date().isoformat()

        self.client.force_authenticate(user=self.committee_a)
        url = reverse('visitor-export')
        response = self.client.get(url, {'date': target_date_str})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response['Content-Type'], 'text/csv')
        self.assertIn(f'attachment; filename="visitor_logs_{target_date_str}.csv"', response['Content-Disposition'])
        
        content = response.content.decode('utf-8')
        self.assertIn("Export Guest", content)
        self.assertIn("Meeting", content)

    def test_retrieve_and_update_guard(self):
        """Verify committee members can retrieve and update guard details."""
        # Create a guard in Society A
        guard = CustomUser.objects.create_user(
            email="guard_to_edit@test.com", username="guard_to_edit", password="password123",
            role='guard', society=self.society_a, first_name="Ramesh", last_name="Singh"
        )
        
        self.client.force_authenticate(user=self.committee_a)
        
        # Retrieve guard info
        url = reverse('guard-detail-update-delete', kwargs={'pk': guard.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['success'], True)
        self.assertEqual(response.data['data']['name'], "Ramesh Singh")
        
        # Update guard info
        update_data = {
            'name': 'Ramesh Kumar Singh',
            'email': 'guard_edited@test.com',
            'phone': '9876543210',
            'password': 'newpassword123',
            'confirm_password': 'newpassword123'
        }
        response = self.client.put(url, update_data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['success'])
        
        # Verify changes in DB
        guard.refresh_from_db()
        self.assertEqual(guard.first_name, "Ramesh")
        self.assertEqual(guard.last_name, "Kumar/Singh" if "/" in guard.last_name else "Kumar Singh")
        self.assertEqual(guard.email, "guard_edited@test.com")
        self.assertEqual(guard.phone, "9876543210")
        self.assertTrue(guard.check_password("newpassword123"))

    def test_visitor_photo_upload_by_guard(self):
        """Guard registers ad-hoc visitor with a photo."""
        self.client.force_authenticate(user=self.guard_a)
        url_create = reverse('visitor-list-create')
        dummy_base64_photo = "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAP//////////////////////////////////////////////////////////////////////////////////////wgALCAABAAEBAREA/8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQABPxA="
        data = {
            'name': 'Visitor With Photo',
            'phone': '9998887776',
            'purpose': 'Delivery',
            'flat_no': '101',
            'wing': 'A',
            'photo': dummy_base64_photo
        }
        response = self.client.post(url_create, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        visitor_id = response.data['data']['id']
        
        # Verify stored photo in DB
        visitor = Visitor.objects.get(pk=visitor_id)
        self.assertEqual(visitor.photo, dummy_base64_photo)
        self.assertEqual(response.data['data']['photo'], dummy_base64_photo)

