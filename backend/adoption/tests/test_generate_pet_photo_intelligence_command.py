import io
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from adoption.models import Organization, Pet, PetPhotoIntelligence


class _CommandFakePhotoClient:
    model = "gpt-5.4-mini"

    def generate_photo_intelligence(self, snapshot):
        return {
            "recommended_cover_index": 0,
            "photo_reviews": [
                {
                    "index": 0,
                    "caption": f"{snapshot['name']} facing the camera.",
                    "quality_flags": [],
                }
            ],
            "_raw_response": {"id": "resp_photo_cmd_1"},
        }


class GeneratePetPhotoIntelligenceCommandTests(TestCase):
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
            photos=["https://example.com/mabel.jpg"],
        )

    @override_settings(WOOFER_AI_PHOTO_INTELLIGENCE_ENABLED=True)
    @patch("adoption.services.openai_pet_photo_client.OpenAIPetPhotoClient.from_settings")
    def test_command_generates_pending_review_records(self, mock_from_settings):
        mock_from_settings.return_value = _CommandFakePhotoClient()

        out = io.StringIO()
        call_command("generate_pet_photo_intelligence", "--limit", "10", stdout=out)

        intelligence = PetPhotoIntelligence.objects.get(pet=self.pet)
        self.assertEqual(
            intelligence.generation_status,
            PetPhotoIntelligence.GenerationStatus.GENERATED,
        )
        self.assertEqual(
            intelligence.review_status,
            PetPhotoIntelligence.ReviewStatus.PENDING,
        )
        self.assertEqual(intelligence.recommended_cover_index, 0)
        self.assertIn("generated=1", out.getvalue())

    @override_settings(WOOFER_AI_PHOTO_INTELLIGENCE_ENABLED=True)
    @patch("adoption.services.openai_pet_photo_client.OpenAIPetPhotoClient.from_settings")
    def test_command_dry_run_writes_nothing(self, mock_from_settings):
        mock_from_settings.return_value = _CommandFakePhotoClient()

        out = io.StringIO()
        call_command("generate_pet_photo_intelligence", "--dry-run", stdout=out)

        self.assertFalse(PetPhotoIntelligence.objects.filter(pet=self.pet).exists())
        self.assertIn("dry_run=True", out.getvalue())
