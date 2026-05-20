from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from apps.accounts.models import CustomUser, Society
from apps.finance.models import Due, Invoice
import datetime
from django.utils import timezone

class InvoiceSystemTests(APITestCase):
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
        
        # Create an unpaid due for resident1
        self.due = Due.objects.create(
            resident=self.resident1,
            society=self.society,
            month=datetime.date(2026, 5, 1),
            amount=1500.00,
            is_paid=False
        )

    def test_invoice_auto_generation_on_payment(self):
        """Test that marking a due as paid automatically creates an Invoice and PDF."""
        # Pre-condition: No invoice exists
        self.assertFalse(Invoice.objects.filter(maintenance=self.due).exists())
        
        # Update is_paid to True
        self.due.is_paid = True
        self.due.paid_at = timezone.now()
        self.due.save()
        
        # Post-condition: Invoice exists
        invoice = Invoice.objects.filter(maintenance=self.due).first()
        self.assertIsNotNone(invoice)
        self.assertEqual(float(invoice.amount), 1500.00)
        self.assertEqual(invoice.user, self.resident1)
        self.assertTrue(invoice.invoice_number.startswith("INV-2026-"))
        self.assertTrue(invoice.invoice_file.name.endswith(".pdf"))
        
    def test_invoice_download_permissions(self):
        """Test that only the owner or admin/committee can download the invoice."""
        # Mark due as paid to generate invoice
        self.due.is_paid = True
        self.due.save()
        invoice = Invoice.objects.get(maintenance=self.due)
        
        url = reverse('invoice-download', kwargs={'pk': invoice.pk})
        
        # Test 1: Anonymous user -> 401 Unauthorized
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        
        # Test 2: Another resident (resident2) -> 403 Forbidden
        self.client.force_authenticate(user=self.resident2)
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        
        # Test 3: The owner (resident1) -> 200 OK
        self.client.force_authenticate(user=self.resident1)
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        
        # Test 4: Admin -> 200 OK
        self.client.force_authenticate(user=self.admin)
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response['Content-Type'], 'application/pdf')
