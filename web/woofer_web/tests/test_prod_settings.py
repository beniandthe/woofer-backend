from pathlib import Path
from unittest import TestCase

from woofer_web import settings_prod


class WebProdSettingsTests(TestCase):
    def test_prod_settings_enable_secure_defaults(self):
        self.assertFalse(settings_prod.DEBUG)
        self.assertEqual(settings_prod.SECURE_PROXY_SSL_HEADER, ("HTTP_X_FORWARDED_PROTO", "https"))
        self.assertTrue(settings_prod.SECURE_SSL_REDIRECT)
        self.assertTrue(settings_prod.SESSION_COOKIE_SECURE)
        self.assertTrue(settings_prod.CSRF_COOKIE_SECURE)
        self.assertTrue(settings_prod.USE_X_FORWARDED_HOST)
        self.assertGreaterEqual(settings_prod.SECURE_HSTS_SECONDS, 31536000)
        self.assertTrue(settings_prod.SECURE_HSTS_INCLUDE_SUBDOMAINS)
        self.assertTrue(settings_prod.SECURE_HSTS_PRELOAD)

    def test_static_root_targets_staticfiles_directory(self):
        self.assertIsInstance(settings_prod.STATIC_ROOT, Path)
        self.assertEqual(settings_prod.STATIC_ROOT.name, "staticfiles")
