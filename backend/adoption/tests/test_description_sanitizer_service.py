from django.test import SimpleTestCase

from adoption.services.description_sanitizer_service import DescriptionSanitizerService


class DescriptionSanitizerServiceTests(SimpleTestCase):
    def test_sanitize_decodes_entities_and_strips_html(self):
        raw = "<p>Sweet&nbsp;girl&#39;s favorite thing is naps.<br>Great with kids.</p>"

        cleaned = DescriptionSanitizerService.sanitize_description(raw)

        self.assertEqual(cleaned, "Sweet girl's favorite thing is naps.\nGreat with kids.")
        self.assertNotIn("&nbsp;", cleaned)
        self.assertNotIn("<p>", cleaned)

    def test_sanitize_removes_zero_width_and_fixes_mojibake(self):
        raw = "Mabelâ€™s favorite toy\u200b is a ballâ€¦"

        cleaned = DescriptionSanitizerService.sanitize_description(raw)

        self.assertEqual(cleaned, "Mabel's favorite toy is a ball...")

    def test_sanitize_handles_control_character_quote_variant(self):
        raw = "Yamaha might be the most go with the flowâ€\x9d dog you'll ever meet."

        cleaned = DescriptionSanitizerService.sanitize_description(raw)

        self.assertEqual(cleaned, 'Yamaha might be the most go with the flow" dog you\'ll ever meet.')

    def test_sanitize_normalizes_list_markup(self):
        raw = "<ul><li>Calm indoors</li><li>Walks nicely on leash</li></ul>"

        cleaned = DescriptionSanitizerService.sanitize_description(raw)

        self.assertEqual(cleaned, "- Calm indoors\n- Walks nicely on leash")

    def test_sanitize_adds_spacing_around_em_dash_variants(self):
        raw = "I’m Riley, also known as Harry—a large dog with a big heart."

        cleaned = DescriptionSanitizerService.sanitize_description(raw)

        self.assertEqual(cleaned, "I'm Riley, also known as Harry - a large dog with a big heart.")
