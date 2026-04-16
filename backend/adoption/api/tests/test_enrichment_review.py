import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from adoption.models import Organization, Pet, PetAIEnrichment, PetPhotoIntelligence
from adoption.services.pet_ai_enrichment_service import PetAIEnrichmentService
from adoption.services.pet_photo_intelligence_service import PetPhotoIntelligenceService


User = get_user_model()


class EnrichmentReviewApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="enrichment-review", password="pass1234")
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.org = Organization.objects.create(
            source="TEST",
            source_org_id="org-1",
            name="Paws Rescue",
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
            publish_state=Pet.PublishState.PUBLISHED,
            listed_at=timezone.now(),
            raw_description="Mabel is calm and affectionate.",
            photos=["https://example.com/mabel-1.jpg"],
        )

        PetAIEnrichment.objects.create(
            pet=self.pet,
            provider=PetAIEnrichment.Provider.OPENAI,
            model_name="gpt-5.4-mini",
            prompt_version=PetAIEnrichmentService.PROMPT_VERSION,
            source_hash=PetAIEnrichmentService.source_hash_for_pet(self.pet),
            generation_status=PetAIEnrichment.GenerationStatus.GENERATED,
            review_status=PetAIEnrichment.ReviewStatus.PENDING,
            summary="Mabel looks calm and steady.",
            fit_signals=[{"label": "Gentle routine", "kind": "strength"}],
            generated_at=timezone.now(),
        )
        PetPhotoIntelligence.objects.create(
            pet=self.pet,
            provider=PetPhotoIntelligence.Provider.OPENAI,
            model_name="gpt-5.4-mini",
            prompt_version=PetPhotoIntelligenceService.PROMPT_VERSION,
            source_hash=PetPhotoIntelligenceService.source_hash_for_pet(self.pet),
            generation_status=PetPhotoIntelligence.GenerationStatus.GENERATED,
            review_status=PetPhotoIntelligence.ReviewStatus.PENDING,
            image_count=1,
            recommended_cover_index=0,
            photo_reviews=[
                {
                    "index": 0,
                    "url": "https://example.com/mabel-1.jpg",
                    "caption": "Mabel facing the camera.",
                    "quality_flags": [],
                }
            ],
            generated_at=timezone.now(),
        )

    def test_enrichment_review_dashboard_returns_summary_and_items(self):
        resp = self.client.get("/api/v1/dashboard/enrichment-review")
        self.assertEqual(resp.status_code, 200)

        payload = json.loads(resp.content.decode("utf-8"))
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["summary"]["total_count"], 2)
        self.assertEqual(len(payload["data"]["items"]), 2)

    def test_enrichment_review_dashboard_filters_by_asset_type(self):
        resp = self.client.get("/api/v1/dashboard/enrichment-review?asset_type=PHOTO")
        self.assertEqual(resp.status_code, 200)

        payload = json.loads(resp.content.decode("utf-8"))
        items = payload["data"]["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["asset_type"], "PHOTO")

    def test_enrichment_review_approve_action_updates_review_status(self):
        resp = self.client.post(
            f"/api/v1/dashboard/enrichment-review/text/{self.pet.pet_id}/approve",
            data={},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)

        payload = json.loads(resp.content.decode("utf-8"))
        self.assertEqual(payload["data"]["item"]["review_status"], "APPROVED")

    def test_enrichment_review_approve_action_blocks_stale_enrichment(self):
        self.pet.raw_description = "Updated description from provider."
        self.pet.save(update_fields=["raw_description"])

        resp = self.client.post(
            f"/api/v1/dashboard/enrichment-review/text/{self.pet.pet_id}/approve",
            data={},
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

        payload = json.loads(resp.content.decode("utf-8"))
        self.assertEqual(payload["error"]["code"], "BAD_REQUEST")
        self.assertIn("stale", str(payload["error"]["details"]).lower())
