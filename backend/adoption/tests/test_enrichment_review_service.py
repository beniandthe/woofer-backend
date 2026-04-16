from django.test import TestCase
from django.utils import timezone

from adoption.models import Organization, Pet, PetAIEnrichment, PetPhotoIntelligence
from adoption.services.enrichment_review_service import (
    EnrichmentReviewService,
    EnrichmentReviewValidationError,
)
from adoption.services.pet_ai_enrichment_service import PetAIEnrichmentService
from adoption.services.pet_photo_intelligence_service import PetPhotoIntelligenceService


class EnrichmentReviewServiceTests(TestCase):
    def setUp(self):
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
            photos=[
                "https://example.com/mabel-1.jpg",
                "https://example.com/mabel-2.jpg",
            ],
        )

    def test_dashboard_marks_text_and_photo_records_stale_when_pet_inputs_change(self):
        PetAIEnrichment.objects.create(
            pet=self.pet,
            provider=PetAIEnrichment.Provider.OPENAI,
            model_name="gpt-5.4-mini",
            prompt_version=PetAIEnrichmentService.PROMPT_VERSION,
            source_hash=PetAIEnrichmentService.source_hash_for_pet(self.pet),
            generation_status=PetAIEnrichment.GenerationStatus.GENERATED,
            review_status=PetAIEnrichment.ReviewStatus.APPROVED,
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
            image_count=2,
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

        self.pet.raw_description = "Mabel is calm, affectionate, and loves quiet mornings."
        self.pet.photos = ["https://example.com/mabel-1.jpg"]
        self.pet.save(update_fields=["raw_description", "photos"])

        dashboard = EnrichmentReviewService.build_dashboard()

        self.assertEqual(dashboard["summary"]["stale_count"], 2)
        self.assertTrue(all(item["is_stale"] for item in dashboard["items"]))

    def test_review_asset_approves_non_stale_generated_record(self):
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

        item = EnrichmentReviewService.review_asset(
            pet_id=str(self.pet.pet_id),
            asset_type="text",
            action="approve",
        )

        self.assertEqual(item["review_status"], "APPROVED")
        self.assertFalse(item["is_stale"])

    def test_review_asset_rejects_stale_generated_record(self):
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
        self.pet.raw_description = "Updated description."
        self.pet.save(update_fields=["raw_description"])

        with self.assertRaises(EnrichmentReviewValidationError):
            EnrichmentReviewService.review_asset(
                pet_id=str(self.pet.pet_id),
                asset_type="TEXT",
                action="approve",
            )
