from decimal import Decimal

from django.urls import reverse
from rest_framework.test import APITestCase

from apps.accounts.models import CustomUser, Resident, Society
from .models import Due, Invoice, MaintenanceLedger


class MonthlyBillingTests(APITestCase):
    def setUp(self):
        self.society = Society.objects.create(name='Court', total_flats=30, is_active=True)
        self.other = Society.objects.create(name='Other', total_flats=5, is_active=True)
        self.manager = self.user('secretary', role='secretary')
        self.client.force_authenticate(self.manager)
        self.first = self.user('101')
        self.second = self.user('102')

    def user(self, name, **extra):
        fields = dict(username=name, email=name + '@example.org', society=self.society,
                      role='resident', is_approved=True, flat_no=name, wing='A')
        return CustomUser.objects.create_user(**{**fields, **extra})

    def save(self, salary='1000', garden='200'):
        return self.client.post(reverse('maintenance-save'), {
            'month': '2026-11', 'staff_salaries': salary, 'garden': garden,
        }, format='json')

    def pay(self, due, ref='original'):
        return self.client.put(reverse('due-mark-paid', args=[due.pk]), {'payment_ref': ref})

    def test_only_one_active_approved_holder_per_flat(self):
        self.user('103', is_approved=False)
        self.user('104', is_active=False)
        duplicate = self.user('alternate', flat_no='101', wing='a')
        Resident.objects.create(society=self.society, user=duplicate, flat_no='101', wing_no='A')
        self.assertEqual(self.save().data['data']['flat_count'], 2)
        self.assertEqual(set(Due.objects.values_list('resident_id', flat=True)), {duplicate.pk, self.second.pk})
        self.assertEqual(Due.objects.get(resident=duplicate).amount, Decimal('600'))

    def test_paid_bill_is_immutable_and_conflict_rolls_back(self):
        self.save()
        due = Due.objects.get(resident=self.first)
        self.assertEqual(self.pay(due).status_code, 200)
        due.refresh_from_db()
        timestamp = due.paid_at
        self.assertEqual(self.save().status_code, 200)
        self.assertEqual(self.pay(due, 'replacement').status_code, 200)
        self.assertEqual(self.save('2000').status_code, 400)
        due.refresh_from_db()
        self.assertTrue(due.is_paid)
        self.assertEqual(due.payment_ref, 'original')
        self.assertEqual(due.paid_at, timestamp)
        self.assertEqual(Invoice.objects.get(maintenance=due).amount, due.amount)
        self.assertEqual(sum(x.amount for x in MaintenanceLedger.objects.all()), Decimal('1200'))

    def test_zero_rounding_and_invalid_input(self):
        self.user('103')
        self.save()
        self.assertEqual(self.save(garden=0).status_code, 200)
        amounts = list(Due.objects.order_by('resident_id').values_list('amount', flat=True))
        self.assertEqual(amounts, [Decimal('333.34'), Decimal('333.33'), Decimal('333.33')])
        self.assertEqual(self.save('500', '-1').status_code, 400)
        self.assertEqual(self.save('bad').status_code, 400)
        self.assertEqual(sum(e.amount for e in MaintenanceLedger.objects.all()), sum(amounts))
        self.assertEqual(self.save(0, 0).status_code, 200)
        self.assertFalse(Due.objects.exists())

    def test_other_society_financial_records_are_out_of_scope(self):
        self.save()
        due = Due.objects.first()
        foreign = self.user('other', society=self.other, role='treasurer')
        self.client.force_authenticate(foreign)
        self.assertEqual(self.pay(due).status_code, 404)
        self.assertEqual(self.client.post(reverse('due-list-create'), {
            'resident': self.first.pk, 'amount': '20', 'month': '2026-12-01'
        }).status_code, 400)
        self.assertEqual(self.client.post(reverse('maintenance-list'), {
            'category': MaintenanceLedger.objects.first().category_id, 'amount': '20', 'month': '2026-12-01'
        }).status_code, 400)
        self.client.force_authenticate(self.manager)
        self.pay(due)
        self.client.force_authenticate(foreign)
        self.assertEqual(self.client.get(reverse('invoice-download', args=[due.invoices.get().pk])).status_code, 403)

    def test_all_pages_include_total_unpaid_count(self):
        for n in range(103, 126):
            self.user(str(n))
        self.save()
        url = reverse('due-list-create')
        first = self.client.get(url).data
        last = self.client.get(url, {'page': 2}).data
        self.assertEqual(first['unpaid_count'], 25)
        self.assertEqual(len(first['results']), 20)
        self.assertEqual(len(last['results']), 5)
        self.assertEqual(len(self.client.get(url, {'page_size': 50}).data['results']), 25)
        self.assertEqual(self.client.get(url, {'search': '124'}).data['count'], 1)

    def test_unassigned_platform_admin_gets_empty_page_and_cannot_issue_bills(self):
        self.save()
        self.client.force_authenticate(self.user('platform', society=None, role='admin'))
        page = self.client.get(reverse('due-list-create'))
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.data['count'], 0)
        self.assertEqual(self.save().status_code, 403)
