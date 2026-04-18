from django.test import TestCase, override_settings
from django.utils import timezone

from adoption.models import Organization, Pet, PetAIEnrichment
from adoption.services.pet_ai_enrichment_service import PetAIEnrichmentService


class _FakeClient:
    model = "gpt-5.4-mini"

    def __init__(self):
        self.calls = 0

    def generate_pet_enrichment(self, snapshot):
        self.calls += 1
        return {
            "summary": "Calm and affectionate, with a sweet routine already shining through.",
            "detail_story": (
                "Hi, I'm Mabel and I love a steady routine.\n\n"
                "I'm calm, affectionate, and ready to settle in with someone who enjoys a gentler pace."
            ),
            "fit_signals": [
                {"label": "Gentle energy", "kind": "strength"},
                {"label": "May prefer a calm home", "kind": "consideration"},
                {"label": "Ask about kid compatibility", "kind": "ask_rescue"},
            ],
            "_raw_response": {"id": "resp_test_123"},
        }


class PetAIEnrichmentServiceTests(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(
            source="TEST",
            source_org_id="org-1",
            name="Test Rescue",
            contact_email="org@example.com",
            location="Seattle, WA",
            is_active=True,
        )
        self.pet = Pet.objects.create(
            source="TEST",
            external_id="pet-1",
            organization=self.org,
            name="Mabel",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now(),
            photos=["https://example.com/mabel.jpg"],
            raw_description="Mabel is calm, affectionate, and loves a steady routine.",
            adoption_requirements=["Requires a yard"],
        )

    @override_settings(WOOFER_AI_ENRICHMENT_ENABLED=True)
    def test_enrich_pet_saves_generated_record_pending_review(self):
        fake_client = _FakeClient()

        enrichment, changed = PetAIEnrichmentService.enrich_pet(self.pet, client=fake_client)

        self.assertTrue(changed)
        self.assertEqual(fake_client.calls, 1)
        self.assertIsNotNone(enrichment)
        self.assertEqual(enrichment.pet, self.pet)
        self.assertEqual(enrichment.model_name, "gpt-5.4-mini")
        self.assertEqual(enrichment.prompt_version, PetAIEnrichmentService.PROMPT_VERSION)
        self.assertEqual(enrichment.generation_status, PetAIEnrichment.GenerationStatus.GENERATED)
        self.assertEqual(enrichment.review_status, PetAIEnrichment.ReviewStatus.PENDING)
        self.assertEqual(
            enrichment.detail_story,
            (
                "Hi, I'm Mabel and I love a steady routine.\n\n"
                "I'm calm, affectionate, and ready to settle in with someone who enjoys a gentler pace."
            ),
        )
        self.assertEqual(
            enrichment.fit_signals,
            [
                {"label": "Gentle energy", "kind": "strength"},
                {"label": "May prefer a calm home", "kind": "consideration"},
                {"label": "Ask about kid compatibility", "kind": "ask_rescue"},
            ],
        )
        self.assertTrue(enrichment.source_hash)
        self.assertEqual(enrichment.input_snapshot["name"], "Mabel")

    @override_settings(WOOFER_AI_ENRICHMENT_ENABLED=True)
    def test_enrich_pet_skips_when_existing_record_is_current(self):
        fake_client = _FakeClient()
        source_hash = PetAIEnrichmentService.source_hash_for_pet(self.pet)
        PetAIEnrichment.objects.create(
            pet=self.pet,
            provider=PetAIEnrichment.Provider.OPENAI,
            model_name="gpt-5.4-mini",
            prompt_version=PetAIEnrichmentService.PROMPT_VERSION,
            source_hash=source_hash,
            generation_status=PetAIEnrichment.GenerationStatus.GENERATED,
            review_status=PetAIEnrichment.ReviewStatus.PENDING,
            summary="Existing summary",
            fit_signals=[{"label": "Gentle energy", "kind": "strength"}],
        )

        enrichment, changed = PetAIEnrichmentService.enrich_pet(self.pet, client=fake_client)

        self.assertFalse(changed)
        self.assertEqual(fake_client.calls, 0)
        self.assertEqual(enrichment.summary, "Existing summary")

    def test_normalize_result_filters_invalid_or_duplicate_fit_signals(self):
        payload = PetAIEnrichmentService._normalize_result(
            {
                "summary": "  Bright and steady.  ",
                "detail_story": "  Hi, I'm bright and steady.\n\nI love a calm home.  ",
                "fit_signals": [
                    {"label": "Gentle energy", "kind": "strength"},
                    {"label": "Gentle energy", "kind": "strength"},
                    {"label": "Ask about cats", "kind": "ask_rescue"},
                    {"label": "", "kind": "strength"},
                    {"label": "Nope", "kind": "unsupported"},
                ],
                "_raw_response": {"id": "resp_test"},
            }
        )

        self.assertEqual(payload.summary, "Bright and steady.")
        self.assertEqual(payload.detail_story, "Hi, I'm bright and steady.\n\nI love a calm home.")
        self.assertEqual(
            payload.fit_signals,
            [
                {"label": "Gentle energy", "kind": "strength"},
                {"label": "Ask about cats", "kind": "ask_rescue"},
            ],
        )

    def test_normalize_result_trims_to_complete_sentences(self):
        payload = PetAIEnrichmentService._normalize_result(
            {
                "summary": (
                    "Hi, I'm Riley aka Harry - a large Staffordshire Bull Terrier mix with a big story and a gentle heart. "
                    "I can be a little shy and sad after losing my family, but I love playing with other dogs and I'm having a great time with my foster's large breed pups. "
                    "I grew up around kids and adults who cared for me."
                ),
                "detail_story": "Hi, I'm Riley.\n\nI love other dogs.",
                "fit_signals": [],
                "_raw_response": {"id": "resp_test"},
            }
        )

        self.assertEqual(
            payload.summary,
            (
                "Hi, I'm Riley aka Harry - a large Staffordshire Bull Terrier mix with a big story and a gentle heart. "
                "I can be a little shy and sad after losing my family, but I love playing with other dogs and I'm having a great time with my foster's large breed pups."
            ),
        )

    def test_trim_summary_protects_abbreviations_when_clipping(self):
        summary = (
            "Hi, I'm Mr. Magoo. I'm a sweet dog who loves a steady routine and a calm home. "
            "I also enjoy quiet walks with my people."
        )

        trimmed = PetAIEnrichmentService._trim_summary_to_complete_sentences(summary)

        self.assertEqual(summary, trimmed)

    def test_trim_summary_drops_incomplete_trailing_fragment_even_under_limit(self):
        summary = (
            "Hi, I'm Riley aka Harry - a large Staffordshire Bull Terrier mix with a big story and a gentle heart. "
            "I can be a little shy and sad after losing my family, but I love playing with other dogs and I'm having a great time with my foster's large breed pups. "
            "I grew up around kids and"
        )

        trimmed = PetAIEnrichmentService._trim_summary_to_complete_sentences(summary)

        self.assertEqual(
            trimmed,
            (
                "Hi, I'm Riley aka Harry - a large Staffordshire Bull Terrier mix with a big story and a gentle heart. "
                "I can be a little shy and sad after losing my family, but I love playing with other dogs and I'm having a great time with my foster's large breed pups."
            ),
        )

    def test_normalize_result_falls_back_to_summary_when_detail_story_missing(self):
        payload = PetAIEnrichmentService._normalize_result(
            {
                "summary": "Hi, I'm Mabel. I love a calm home.",
                "detail_story": "",
                "fit_signals": [],
                "_raw_response": {"id": "resp_test"},
            }
        )

        self.assertEqual(payload.detail_story, "Hi, I'm Mabel. I love a calm home.")
