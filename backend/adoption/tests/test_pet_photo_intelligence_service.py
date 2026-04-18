from django.test import TestCase, override_settings
from django.utils import timezone

from adoption.models import Organization, Pet, PetPhotoIntelligence
from adoption.services.pet_photo_intelligence_service import PetPhotoIntelligenceService


class _FakePhotoClient:
    model = "gpt-5.4-mini"

    def __init__(self):
        self.calls = 0

    def generate_photo_intelligence(self, snapshot):
        self.calls += 1
        return {
            "recommended_cover_index": 0,
            "photo_reviews": [
                {
                    "index": 0,
                    "caption": "Mabel standing outside and looking toward the camera.",
                    "quality_flags": [],
                },
                {
                    "index": 1,
                    "caption": "Close-up portrait with soft light.",
                    "quality_flags": ["duplicate_photo", "duplicate_photo"],
                },
            ],
            "_raw_response": {"id": "resp_photo_123"},
        }


class PetPhotoIntelligenceServiceTests(TestCase):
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
            publish_state=Pet.PublishState.PUBLISHED,
            listed_at=timezone.now(),
            photos=[
                "https://example.com/mabel-1.jpg",
                "https://example.com/mabel-2.jpg",
            ],
        )

    @override_settings(WOOFER_AI_PHOTO_INTELLIGENCE_ENABLED=True)
    def test_analyze_pet_saves_generated_record_pending_review(self):
        fake_client = _FakePhotoClient()

        intelligence, changed = PetPhotoIntelligenceService.analyze_pet(
            self.pet,
            client=fake_client,
        )

        self.assertTrue(changed)
        self.assertEqual(fake_client.calls, 1)
        self.assertIsNotNone(intelligence)
        self.assertEqual(intelligence.pet, self.pet)
        self.assertEqual(intelligence.model_name, "gpt-5.4-mini")
        self.assertEqual(intelligence.prompt_version, PetPhotoIntelligenceService.PROMPT_VERSION)
        self.assertEqual(
            intelligence.generation_status,
            PetPhotoIntelligence.GenerationStatus.GENERATED,
        )
        self.assertEqual(
            intelligence.review_status,
            PetPhotoIntelligence.ReviewStatus.PENDING,
        )
        self.assertEqual(intelligence.image_count, 2)
        self.assertEqual(intelligence.recommended_cover_index, 0)
        self.assertEqual(
            intelligence.photo_reviews,
            [
                {
                    "index": 0,
                    "url": "https://example.com/mabel-1.jpg",
                    "caption": "Mabel standing outside and looking toward the camera.",
                    "quality_flags": [],
                },
                {
                    "index": 1,
                    "url": "https://example.com/mabel-2.jpg",
                    "caption": "Close-up portrait with soft light.",
                    "quality_flags": ["duplicate_photo"],
                },
            ],
        )

    @override_settings(WOOFER_AI_PHOTO_INTELLIGENCE_ENABLED=True)
    def test_analyze_pet_skips_when_existing_record_is_current(self):
        fake_client = _FakePhotoClient()
        source_hash = PetPhotoIntelligenceService.source_hash_for_pet(self.pet)
        PetPhotoIntelligence.objects.create(
            pet=self.pet,
            provider=PetPhotoIntelligence.Provider.OPENAI,
            model_name="gpt-5.4-mini",
            prompt_version=PetPhotoIntelligenceService.PROMPT_VERSION,
            source_hash=source_hash,
            generation_status=PetPhotoIntelligence.GenerationStatus.GENERATED,
            review_status=PetPhotoIntelligence.ReviewStatus.PENDING,
            image_count=2,
            recommended_cover_index=0,
            photo_reviews=[
                {
                    "index": 0,
                    "url": "https://example.com/mabel-1.jpg",
                    "caption": "Existing cover",
                    "quality_flags": [],
                }
            ],
        )

        intelligence, changed = PetPhotoIntelligenceService.analyze_pet(
            self.pet,
            client=fake_client,
        )

        self.assertFalse(changed)
        self.assertEqual(fake_client.calls, 0)
        self.assertEqual(intelligence.photo_reviews[0]["caption"], "Existing cover")

    def test_normalize_result_filters_invalid_indexes_and_flags(self):
        payload = PetPhotoIntelligenceService._normalize_result(
            {
                "recommended_cover_index": 4,
                "photo_reviews": [
                    {
                        "index": 1,
                        "caption": "  Calm portrait  ",
                        "quality_flags": ["logo_heavy", "logo_heavy", "bad_flag"],
                    },
                    {
                        "index": 3,
                        "caption": "Ignored",
                        "quality_flags": [],
                    },
                    {
                        "index": 0,
                        "caption": "",
                        "quality_flags": ["text_heavy"],
                    },
                ],
                "_raw_response": {"id": "resp_photo"},
            },
            snapshot={
                "photos": [
                    {"index": 0, "url": "https://example.com/0.jpg"},
                    {"index": 1, "url": "https://example.com/1.jpg"},
                ]
            },
        )

        self.assertIsNone(payload.recommended_cover_index)
        self.assertEqual(
            payload.photo_reviews,
            [
                {
                    "index": 1,
                    "url": "https://example.com/1.jpg",
                    "caption": "Calm portrait",
                    "quality_flags": ["logo_heavy"],
                }
            ],
        )

    def test_build_snapshot_shortlists_to_three_photos(self):
        self.pet.photos = [
            "https://example.com/mabel-1.jpg",
            "https://example.com/mabel-2.jpg",
            "https://example.com/mabel-3.jpg",
            "https://example.com/mabel-4.jpg",
        ]

        snapshot = PetPhotoIntelligenceService.build_snapshot(self.pet)

        self.assertEqual(
            snapshot["photos"],
            [
                {"index": 0, "url": "https://example.com/mabel-1.jpg"},
                {"index": 1, "url": "https://example.com/mabel-2.jpg"},
                {"index": 2, "url": "https://example.com/mabel-3.jpg"},
            ],
        )
