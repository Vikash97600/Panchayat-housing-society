from types import SimpleNamespace
from unittest.mock import patch

import httpx
from django.core.cache import cache
from django.test import override_settings
from groq import NotFoundError
from rest_framework.test import APITestCase

from apps.accounts.models import CustomUser, Society
from common.services.pdf_service import chunk_text
from .models import Bylaw


def missing_model():
    response = httpx.Response(404, request=httpx.Request('POST', 'https://example.org'))
    return NotFoundError('private provider detail', response=response, body={'code': 'model_not_found'})


@override_settings(GROQ_API_KEY='test', GROQ_BYLAW_MODEL='primary', GROQ_BYLAW_FALLBACK_MODEL='backup')
class BylawAnswerTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        society = Society.objects.create(name='Test Court', total_flats=12, is_active=True)
        user = CustomUser.objects.create_user(username='test', society=society, role='resident', is_approved=True)
        self.client.force_authenticate(user)
        self.bylaw = Bylaw.objects.create(society=society, uploaded_by=user, title='Rules',
                                          extracted_text='Rule 1. The gym opens at 6 AM.')
        mock = patch('groq.Groq')
        self.addCleanup(mock.stop)
        self.create = mock.start().return_value.__enter__.return_value.chat.completions.create

    def ask(self):
        return self.client.post('/api/bylaws/ask/', {'question': 'Gym hours?'}, format='json')

    def test_missing_model_retries_with_fallback_and_caches_success(self):
        choice = SimpleNamespace(message=SimpleNamespace(content='6 AM'), finish_reason='stop')
        self.create.side_effect = [missing_model(), SimpleNamespace(choices=[choice])]
        for _ in range(2):
            self.assertEqual(self.ask().data['data']['answer'], '6 AM')
        self.assertEqual([call.kwargs['model'] for call in self.create.call_args_list], ['primary', 'backup'])
        self.bylaw.is_active = False
        self.bylaw.save()
        self.assertEqual(self.ask().status_code, 404)

    def test_provider_details_are_private_and_errors_are_not_cached(self):
        self.create.side_effect = missing_model()
        for _ in range(2):
            response = self.ask()
            self.assertEqual(response.status_code, 503)
            self.assertNotIn('private provider detail', response.data['message'])
        self.assertEqual(self.create.call_count, 4)

    def test_final_chunk_is_only_returned_once(self):
        self.assertEqual(chunk_text(self.bylaw.extracted_text), [self.bylaw.extracted_text])
