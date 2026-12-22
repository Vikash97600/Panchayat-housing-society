import os
import runpy
import sys
from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, override_settings
from panchayat import settings
from redis.exceptions import ConnectionError

from .checks import check_production_redis


class DeploymentTests(SimpleTestCase):
    def settings_for(self, **overrides):
        env = {
            'DEBUG': 'False', 'SECRET_KEY': 'test-' * 12, 'ALLOWED_HOSTS': 'society.example.org',
            'DB_USER': 'app', 'DB_PASSWORD': 'test', 'REDIS_URL': 'redis://localhost:6379/0',
            **overrides,
        }
        with (patch.dict(os.environ, env, clear=True), patch('dotenv.load_dotenv'),
              patch.object(sys, 'path', sys.path.copy())):
            return runpy.run_path(settings.__file__)

    def test_requires_specific_hosts_and_redis(self):
        for override in ({'ALLOWED_HOSTS': '*'}, {'ALLOWED_HOSTS': ''}, {'REDIS_URL': ''},
                         {'CORS_ALLOWED_ORIGINS': '*'}, {'CSRF_TRUSTED_ORIGINS': 'https://*.example.org'}):
            with self.subTest(override=override), self.assertRaises(ImproperlyConfigured):
                self.settings_for(**override)

    def test_same_origin_defaults_and_shared_redis(self):
        config = self.settings_for()
        self.assertEqual(config['ALLOWED_HOSTS'], ['society.example.org'])
        self.assertFalse(config['CORS_ALLOW_ALL_ORIGINS'])
        self.assertEqual(config['CORS_ALLOWED_ORIGINS'], [])
        self.assertEqual(config['CACHES']['default']['LOCATION'], config['REDIS_URL'])
        self.assertEqual(config['CHANNEL_LAYERS']['default']['CONFIG']['hosts'], [config['REDIS_URL']])
        self.assertNotIn('SECURE_PROXY_SSL_HEADER', config)

    @override_settings(DEBUG=False, REDIS_URL='redis://localhost/0', CACHE_URL='redis://localhost/1')
    @patch('apps.alerts.checks.Redis.from_url')
    def test_deploy_check_reports_unavailable_services_without_credentials(self, connect):
        connect.side_effect = ConnectionError('private connection string')
        errors = check_production_redis(None)
        self.assertEqual([err.id for err in errors], ['alerts.E001', 'alerts.E001'])
        self.assertNotIn('private connection string', str(errors))
