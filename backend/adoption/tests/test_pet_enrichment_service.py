from django.test import SimpleTestCase
from adoption.services.pet_enrichment_service import PetEnrichmentService

class PetEnrichmentServiceTests(SimpleTestCase):
    def test_returns_none_on_empty(self):
        self.assertIsNone(PetEnrichmentService.generate_fun_neutral_summary(None))
        self.assertIsNone(PetEnrichmentService.generate_fun_neutral_summary("   "))

    def test_fun_but_neutral(self):
        raw = "Sweet, friendly, playful girl. Great with kids. Loves walks."
        out = PetEnrichmentService.generate_fun_neutral_summary(raw)
        self.assertTrue(out.startswith("I'm "))
        self.assertIn("sweet", out.lower())
        self.assertIn("friendly", out.lower())
        # neutral, should not contain hype words we didn't provide
        self.assertNotIn("perfect", out.lower())
        self.assertTrue(len(out) <= PetEnrichmentService.MAX_LEN)

    def test_enrichment_sanitizes_description_before_summarizing(self):
        raw = "<p>Sweet&nbsp;girl&#39;s favorite thing is naps.</p><p>Great with kids.</p>"

        out = PetEnrichmentService.generate_fun_neutral_summary(raw)

        self.assertIsNotNone(out)
        self.assertNotIn("&nbsp;", out)
        self.assertNotIn("&#39;", out)

    def test_generate_first_person_feed_summary_rewrites_pet_name_lead(self):
        raw = "Maple settles in quickly and loves a steady routine. She relaxes best after a calm walk."

        out = PetEnrichmentService.generate_first_person_feed_summary(raw, pet_name="Maple", species="DOG")

        self.assertEqual(out, "I settle in quickly and love a steady routine.")

    def test_to_first_person_summary_rewrites_short_ai_style_copy(self):
        out = PetEnrichmentService.to_first_person_summary(
            "Gentle and ready for a calm home.",
            pet_name="Maple",
            species="DOG",
        )
        self.assertEqual(out, "I'm gentle and ready for a calm home.")
