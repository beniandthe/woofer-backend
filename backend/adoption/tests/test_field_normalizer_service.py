from django.test import SimpleTestCase

from adoption.services.field_normalizer_service import FieldNormalizerService


class FieldNormalizerServiceTests(SimpleTestCase):
    def test_normalize_name_title_cases_long_all_caps_but_keeps_short_acronyms(self):
        self.assertEqual(FieldNormalizerService.normalize_name("MILLIE"), "Millie")
        self.assertEqual(FieldNormalizerService.normalize_name("MJ"), "MJ")
        self.assertEqual(FieldNormalizerService.normalize_name("DANDIE - OS"), "Dandie - OS")

    def test_normalize_long_text_removes_low_signal_boilerplate(self):
        raw = (
            "Bella is a calm and affectionate dog who loves routines. "
            "Please watch the video at the end of the photos. "
            "If you are interested in Bella, please contact foster@example.org. "
            "*** Click here to sponsor this dog! ***"
        )

        cleaned = FieldNormalizerService.normalize_long_text(raw)

        self.assertIn("Bella is a calm and affectionate dog who loves routines.", cleaned)
        self.assertNotIn("watch the video", cleaned.lower())
        self.assertNotIn("foster@example.org", cleaned.lower())
        self.assertNotIn("sponsor", cleaned.lower())

    def test_normalize_requirement_items_dedupes_and_trims(self):
        items = ["  requires a yard  ", "Requires a yard", "", "good with kids"]

        cleaned = FieldNormalizerService.normalize_requirement_items(items)

        self.assertEqual(cleaned, ["Requires a yard", "Good with kids"])

    def test_paragraphs_from_text_preserves_heading_style_line_breaks(self):
        raw = (
            "Meet Dandie - Your Easygoing Sidekick\n"
            "Dandie is happiest by your side.\n"
            "Adventure Buddy: He loves car rides.\n"
            "Best Home: A calm home with steady routines."
        )

        paragraphs = FieldNormalizerService.paragraphs_from_text(raw)

        self.assertGreaterEqual(len(paragraphs), 3)
        self.assertIn("Adventure Buddy: He loves car rides.", paragraphs)

    def test_normalize_breed_name_standardizes_common_provider_variants(self):
        self.assertEqual(
            FieldNormalizerService.normalize_breed_name("AUSTRALIAN CATTLE DOG/BLUE HEELER"),
            "Australian Cattle Dog / Blue Heeler",
        )
        self.assertEqual(
            FieldNormalizerService.normalize_breed_name("Poodle (standard)"),
            "Poodle (Standard)",
        )
