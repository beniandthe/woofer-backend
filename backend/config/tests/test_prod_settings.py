from pathlib import Path
from unittest import TestCase

from config.settings import prod


class BackendProdSettingsTests(TestCase):
    def test_prod_settings_enable_secure_defaults(self):
        self.assertFalse(prod.DEBUG)
        self.assertFalse(prod.WOOFER_ALLOW_DEV_AUTH)
        self.assertEqual(prod.SECURE_PROXY_SSL_HEADER, ("HTTP_X_FORWARDED_PROTO", "https"))
        self.assertTrue(prod.SECURE_SSL_REDIRECT)
        self.assertTrue(prod.SESSION_COOKIE_SECURE)
        self.assertTrue(prod.CSRF_COOKIE_SECURE)
        self.assertTrue(prod.USE_X_FORWARDED_HOST)
        self.assertGreaterEqual(prod.SECURE_HSTS_SECONDS, 31536000)
        self.assertTrue(prod.SECURE_HSTS_INCLUDE_SUBDOMAINS)
        self.assertTrue(prod.SECURE_HSTS_PRELOAD)

    def test_static_root_targets_staticfiles_directory(self):
        self.assertIsInstance(prod.STATIC_ROOT, Path)
        self.assertEqual(prod.STATIC_ROOT.name, "staticfiles")
