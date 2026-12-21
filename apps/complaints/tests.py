from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from apps.accounts.models import CustomUser, Society
from apps.complaints.models import Complaint

class ComplaintTests(APITestCase):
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

        # Users for Society B
        self.committee_b = CustomUser.objects.create_user(
            email="committee_b@test.com", username="committee_b", password="password123",
            role='secretary', society=self.society_b
        )
        self.resident_b = CustomUser.objects.create_user(
            email="resident_b@test.com", username="resident_b", password="password123",
            role='resident', society=self.society_b, flat_no="202", wing="B"
        )

        self.dummy_proof = "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAP//////////////////////////////////////////////////////////////////////////////////////wgALCAABAAEBAREA/8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQABPxA="

    def test_assign_and_change_status_without_losing_assignee(self):
        self.committee_a.is_approved = True
        self.committee_a.save()
        self.committee_b.is_approved = True
        self.committee_b.save()
        issue = Complaint.objects.create(society=self.society_a, submitted_by=self.resident_a,
                                         title='Lift', description='Stopped', category='lift')
        url = reverse('complaint-detail', args=[issue.pk])
        self.client.force_authenticate(self.committee_a)
        self.assertEqual(self.client.patch(url, {'assigned_to': self.committee_b.pk}).status_code, 400)
        self.assertEqual(self.client.patch(url, {'assigned_to': self.committee_a.pk}).status_code, 200)
        self.assertEqual(self.client.patch(url, {'status': 'in_progress'}).status_code, 200)
        issue.refresh_from_db()
        self.assertEqual(issue.assigned_to, self.committee_a)

    def test_create_complaint_with_proof_image(self):
        """Verify that a resident can submit a complaint with a proof photo."""
        self.client.force_authenticate(user=self.resident_a)
        url = reverse('complaint-list-create')
        data = {
            'title': 'Leaky Pipe',
            'description': 'Water leaking from the kitchen sink.',
            'category': 'plumbing',
            'priority': 'medium',
            'proof_image': self.dummy_proof
        }
        
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data['success'])
        
        complaint_id = response.data['data']['id']
        self.assertEqual(response.data['data']['proof_image'], self.dummy_proof)
        
        # Verify DB contents
        complaint = Complaint.objects.get(pk=complaint_id)
        self.assertEqual(complaint.proof_image, self.dummy_proof)
        self.assertEqual(complaint.submitted_by, self.resident_a)
        self.assertEqual(complaint.society, self.society_a)

    def test_resident_retrieve_complaint_detail_with_proof(self):
        """Verify that a resident can view details of their own complaint including the proof image."""
        complaint = Complaint.objects.create(
            title="Sparks from Switch",
            description="Switch sparks when turned on.",
            category="electrical",
            priority="urgent",
            proof_image=self.dummy_proof,
            society=self.society_a,
            submitted_by=self.resident_a
        )
        
        self.client.force_authenticate(user=self.resident_a)
        url = reverse('complaint-detail', kwargs={'pk': complaint.pk})
        
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['proof_image'], self.dummy_proof)

    def test_committee_retrieve_complaint_detail_with_proof(self):
        """Verify that a committee member can retrieve a complaint details and see the proof image."""
        complaint = Complaint.objects.create(
            title="Elevator Jerking",
            description="Lift jerks on the 3rd floor.",
            category="lift",
            priority="urgent",
            proof_image=self.dummy_proof,
            society=self.society_a,
            submitted_by=self.resident_a
        )
        
        self.client.force_authenticate(user=self.committee_a)
        url = reverse('complaint-detail', kwargs={'pk': complaint.pk})
        
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['proof_image'], self.dummy_proof)

    def test_cross_society_complaint_isolation(self):
        """Verify that residents from a different society cannot access a complaint details."""
        complaint = Complaint.objects.create(
            title="Sparks from Switch",
            description="Switch sparks when turned on.",
            category="electrical",
            priority="urgent",
            proof_image=self.dummy_proof,
            society=self.society_a,
            submitted_by=self.resident_a
        )
        
        # Resident B tries to view details
        self.client.force_authenticate(user=self.resident_b)
        url = reverse('complaint-detail', kwargs={'pk': complaint.pk})
        
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        
        # Committee B tries to view details
        self.client.force_authenticate(user=self.committee_b)
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
