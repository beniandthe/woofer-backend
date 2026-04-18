import io
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from adoption.models import Organization, Pet, PetAIEnrichment


class _CommandFakeClient:
    model = "gpt-5.4-mini"

    def generate_pet_enrichment(self, snapshot):
        return {
            "summary": f"{snapshot['name']} already sounds warm and steady.",
            "detail_story": (
                f"Hi, I'm {snapshot['name']}. "
                "I'm settling in and showing more of my personality every day."
            ),
            "fit_signals": [{"label": "Gentle energy", "kind": "strength"}],
            "_raw_response": {"id": "resp_cmd_1"},
        }


class GeneratePetAIEnrichmentCommandTests(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(
            source="TEST",
            source_org_id="org-1",
            name="Org",
            contact_email="org@example.com",
            location="Los Angeles, CA",
            is_active=True,
        )
        self.pet = Pet.objects.create(
            source="TEST",
            external_id="pet-1",
            organization=self.org,
            name="Mabel",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            publish_state=Pet.PublishState.PUBLISHED,
            listed_at=timezone.now(),
            raw_description="Mabel is sweet, steady, and affectionate.",
        )

    @override_settings(WOOFER_AI_ENRICHMENT_ENABLED=True)
    @patch("adoption.services.openai_pet_enrichment_client.OpenAIPetEnrichmentClient.from_settings")
    def test_command_generates_pending_review_records(self, mock_from_settings):
        mock_from_settings.return_value = _CommandFakeClient()

        out = io.StringIO()
        call_command("generate_pet_ai_enrichment", "--limit", "10", stdout=out)

        enrichment = PetAIEnrichment.objects.get(pet=self.pet)
        self.assertEqual(enrichment.generation_status, PetAIEnrichment.GenerationStatus.GENERATED)
        self.assertEqual(enrichment.review_status, PetAIEnrichment.ReviewStatus.PENDING)
        self.assertIn("generated=1", out.getvalue())

    @override_settings(WOOFER_AI_ENRICHMENT_ENABLED=True)
    @patch("adoption.services.openai_pet_enrichment_client.OpenAIPetEnrichmentClient.from_settings")
    def test_command_dry_run_writes_nothing(self, mock_from_settings):
        mock_from_settings.return_value = _CommandFakeClient()

        out = io.StringIO()
        call_command("generate_pet_ai_enrichment", "--dry-run", stdout=out)

        self.assertFalse(PetAIEnrichment.objects.filter(pet=self.pet).exists())
        self.assertIn("dry_run=True", out.getvalue())
