from datetime import timedelta
from unittest.mock import patch

from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import CustomUser, PasswordResetToken, Resident, Society


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
                   DEFAULT_FROM_EMAIL='help@example.org')
class AccountFlowTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.society = Society.objects.create(name='Sample Court', total_flats=12, is_active=True)
        self.other = Society.objects.create(name='Other Court', total_flats=10)
        self.password = 'DemoPassword!91'
        self.admin = CustomUser.objects.create_user(
            username='reviewer', email='reviewer@example.org', role='admin',
            is_approved=True, password=self.password)
        self.data = dict(email='New@example.org', first_name='Test', last_name='Resident',
                         password=self.password, password_confirm=self.password,
                         society=self.society.pk, flat_no='401', wing='B', phone='9000000000')

    def post(self, action, **data):
        return self.client.post('/api/auth/' + action + '/', data, format='json')

    def register(self, **changes):
        return self.post('register', **{**self.data, **changes})

    def test_resident_registration_to_login(self):
        page = self.client.get('/register/')
        self.assertContains(page, 'Sample Court')
        self.assertNotContains(page, 'Other Court')
        self.assertEqual(self.register().status_code, 201)
        user = CustomUser.objects.get(email='new@example.org')
        self.assertEqual(user.get_full_name(), 'Test Resident')
        self.assertFalse(user.is_approved)
        self.assertFalse(Resident.objects.exists())
        credentials = dict(email=self.data['email'], password=self.password)
        self.assertIn(self.post('login', **credentials).status_code, (401, 403))
        self.client.force_authenticate(self.admin)
        url = f'/api/auth/users/{user.pk}/approve/'
        self.assertEqual(self.client.put(url).status_code, 200)
        self.assertEqual(self.client.put(url).status_code, 200)
        self.assertEqual(Resident.objects.get(user=user).wing_no, 'B')
        self.client.force_authenticate(None)
        self.assertEqual(self.post('login', **credentials).data['data']['user']['role'], 'resident')
        self.assertEqual(self.register(email='other@example.org').status_code, 400)

    def test_admin_role_creation_requires_admin_authentication(self):
        data = dict(email='manager@example.org', first_name='Manager', role='committee',
                    society=self.society.pk, password=self.password, password_confirm=self.password)
        self.assertEqual(self.post('register', **data).status_code, 400)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.post('register', **data).status_code, 201)
        manager = CustomUser.objects.get(email=data['email'])
        self.assertEqual(manager.society, self.society)
        self.assertFalse(manager.is_approved)
        data.update(role='admin', email='another@example.org')
        del data['society']
        self.client.force_authenticate(manager)
        self.assertEqual(self.post('register', **data).status_code, 400)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.post('register', **data).status_code, 201)

    def test_public_links_and_all_login_roles(self):
        home = self.client.get('/')
        self.assertTemplateUsed(home, 'landing/home.html')
        self.assertContains(home, 'Smarter Societies.')
        self.assertContains(home, '/api/auth/me/')
        self.assertNotContains(home, 'location.href')
        landing = self.client.get('/welcome/')
        self.assertNotContains(landing, '/api/auth/me/')
        self.assertContains(landing, 'href="/register/"')
        self.assertContains(landing, 'href="/login/"')
        for role, _ in CustomUser.ROLE_CHOICES:
            user = CustomUser.objects.create_user(username=role, email=role + '@example.org',
                                                  password=self.password, role=role, is_approved=True,
                                                  society=self.society)
            response = self.post('login', email=user.email, password=self.password)
            self.assertEqual(response.data['data']['user']['role'], role)
            auth = 'Bearer ' + response.data['data']['access']
            self.assertEqual(self.client.get('/api/auth/me/', HTTP_AUTHORIZATION=auth).status_code, 200)

    def test_reject_invalid_or_duplicate_requests(self):
        for change in [dict(society=None), dict(society=self.other.pk), dict(role='admin'),
                       dict(phone='abc'), dict(wing=''), dict(flat_no=''), dict(first_name=''),
                       dict(password_confirm='wrong'), dict(email='bad'),
                       dict(password='12345678', password_confirm='12345678')]:
            self.assertEqual(self.register(**change).status_code, 400)
        self.assertEqual(self.register().status_code, 201)
        self.assertEqual(self.register(email='NEW@example.org').status_code, 400)
        self.assertEqual(CustomUser.objects.filter(role='resident').count(), 1)

    def test_cross_society_approval_and_competing_flat_claims(self):
        self.register()
        self.register(email='second@example.org')
        first, second = CustomUser.objects.filter(role='resident').order_by('pk')
        committee = CustomUser.objects.create_user(username='manager', role='committee',
                                                  society=self.other, is_approved=True)
        self.client.force_authenticate(committee)
        url = f'/api/auth/users/{first.pk}/approve/'
        self.assertEqual(self.client.put(url).status_code, 404)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.put(url).status_code, 200)
        self.assertEqual(self.client.put(f'/api/auth/users/{second.pk}/approve/').status_code, 409)
        second.refresh_from_db()
        self.assertFalse(second.is_approved)

    def request_code(self):
        response = self.post('forgot-password', email=self.admin.email)
        self.assertEqual(response.data, self.post('forgot-password', email='absent@example.org').data)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.admin.email])
        code = mail.outbox[0].body.strip().splitlines()[-1]
        self.assertNotIn(code, response.content.decode())
        self.assertNotEqual(PasswordResetToken.objects.get().token, code)
        return code

    def reset(self, code, password='NewPassphrase!73'):
        return self.post('reset-password', token=code, password=password, password_confirm=password)

    def test_email_only_single_use_reset_and_session_revocation(self):
        login = self.post('login', email=self.admin.email, password=self.password)
        token = login.data['data']['access']
        code = self.request_code()
        self.assertEqual(self.reset('wrong').status_code, 400)
        self.assertEqual(self.reset(code, '12345678').status_code, 400)
        self.assertEqual(self.reset(code).status_code, 200)
        self.assertEqual(self.reset(code).status_code, 400)
        self.assertEqual(self.client.get('/api/auth/me/', HTTP_AUTHORIZATION='Bearer ' + token).status_code, 401)
        self.assertEqual(self.post('login', email=self.admin.email, password=self.password).status_code, 401)
        self.assertEqual(self.post('login', email=self.admin.email, password='NewPassphrase!73').status_code, 200)

    def test_expiry_and_replacement(self):
        code = self.request_code()
        self.post('forgot-password', email=self.admin.email)
        self.assertEqual(len(mail.outbox), 1)
        cache.clear()
        self.post('forgot-password', email=self.admin.email)
        self.assertEqual(self.reset(code).status_code, 400)
        PasswordResetToken.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.reset(mail.outbox[-1].body.strip().splitlines()[-1]).status_code, 400)

    @patch('apps.accounts.views.send_mail', side_effect=OSError)
    def test_mail_failure_leaves_no_code(self, send):
        result = self.post('forgot-password', email=self.admin.email)
        self.assertEqual(result.data, self.post('forgot-password', email='absent@example.org').data)
        send.assert_called_once()
        self.assertFalse(PasswordResetToken.objects.exists())

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend', EMAIL_HOST='')
    def test_missing_mail_configuration(self):
        for address in [self.admin.email, 'missing@example.org']:
            self.assertEqual(self.post('forgot-password', email=address).status_code, 503)
        self.assertFalse(PasswordResetToken.objects.exists())
