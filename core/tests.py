from django.test import TestCase

from core.models import SiteSettings


class SiteSettingsTests(TestCase):
    def test_default_currency_is_omr(self):
        settings = SiteSettings.load()
        self.assertEqual(settings.currency, 'OMR')
