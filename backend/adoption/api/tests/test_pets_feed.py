import json
from unittest.mock import patch
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.test import override_settings
from rest_framework.test import APIClient
from accounts.models import User
from adoption.models import Organization, Pet, RiskClassification, Interest, AdopterProfile, PetAIEnrichment, PetPhotoIntelligence
from adoption.api.serializers.pets_feed import PetFeedItemSerializer
from adoption.services.pet_feed_service import PetFeedService
from adoption.services.pet_ai_enrichment_service import PetAIEnrichmentService
from adoption.services.pet_photo_intelligence_service import PetPhotoIntelligenceService
from django.utils import timezone
from django.contrib.auth import get_user_model

User = get_user_model()

class PetsFeedTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="u", password="pass1234")
        self.org = Organization.objects.create(
            source="TEST",
            source_org_id="org1",
            name="Test Org",
            contact_email="o@example.com",
            location="LA",
            is_active=True,
        )
        self.pet = Pet.objects.create(
            source="TEST",
            external_id="p1a",
            organization=self.org,
            name="Pet 1",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now(),
            last_seen_at=timezone.now(),
            photos=[],
            raw_description="",
            temperament_tags=[],
        )


    def test_feed_is_enveloped_and_paginates_with_cursor(self):
        now = timezone.now()

        # Create several pets so pagination is meaningful
        for i in range(6):
            Pet.objects.create(
                source="TEST",
                external_id=f"p{i}",
                organization=self.org,
                name=f"Pet {i}",
                species=Pet.Species.DOG,
                status=Pet.Status.ACTIVE,
                listed_at=now,
                photos=[],
                ai_description="x",
                temperament_tags=[],
            )

        client = APIClient()
        client.force_authenticate(user=self.user)

        first = client.get("/api/v1/pets?limit=2")
        self.assertEqual(first.status_code, 200)
        p1 = json.loads(first.content.decode("utf-8"))
        self.assertTrue(p1["ok"])

        c = p1["data"]["next_cursor"]
        self.assertIsNotNone(c)

        second = client.get(f"/api/v1/pets?limit=2&cursor={c}")
        self.assertEqual(second.status_code, 200)
        p2 = json.loads(second.content.decode("utf-8"))
        self.assertTrue(p2["ok"])

        ids1 = {item["pet_id"] for item in p1["data"]["items"]}
        ids2 = {item["pet_id"] for item in p2["data"]["items"]}
        self.assertTrue(ids1.isdisjoint(ids2))

    def test_best_match_pagination_does_not_repeat_after_diversity_mixing(self):
        now = timezone.now()

        normal_1 = Pet.objects.create(
            source="TEST",
            external_id="normal-1",
            organization=self.org,
            name="Normal 1",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=now,
            photos=[],
            ai_description="x",
            temperament_tags=[],
        )
        normal_2 = Pet.objects.create(
            source="TEST",
            external_id="normal-2",
            organization=self.org,
            name="Normal 2",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=now - timezone.timedelta(minutes=1),
            photos=[],
            ai_description="x",
            temperament_tags=[],
        )
        boosted_1 = Pet.objects.create(
            source="TEST",
            external_id="boosted-1",
            organization=self.org,
            name="Boosted 1",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=now - timezone.timedelta(days=10),
            photos=[],
            ai_description="x",
            temperament_tags=[],
        )
        boosted_2 = Pet.objects.create(
            source="TEST",
            external_id="boosted-2",
            organization=self.org,
            name="Boosted 2",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=now - timezone.timedelta(days=11),
            photos=[],
            ai_description="x",
            temperament_tags=[],
        )
        boosted_3 = Pet.objects.create(
            source="TEST",
            external_id="boosted-3",
            organization=self.org,
            name="Boosted 3",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=now - timezone.timedelta(days=12),
            photos=[],
            ai_description="x",
            temperament_tags=[],
        )

        RiskClassification.objects.create(pet=boosted_1, is_long_stay=True)
        RiskClassification.objects.create(pet=boosted_2, is_long_stay=True)
        RiskClassification.objects.create(pet=boosted_3, is_long_stay=True)

        client = APIClient()
        client.force_authenticate(user=self.user)

        first = client.get("/api/v1/pets?limit=3&mode=best_match")
        self.assertEqual(first.status_code, 200)
        page_1 = json.loads(first.content.decode("utf-8"))
        ids_1 = [item["pet_id"] for item in page_1["data"]["items"]]

        second = client.get(f"/api/v1/pets?limit=3&mode=best_match&cursor={page_1['data']['next_cursor']}")
        self.assertEqual(second.status_code, 200)
        page_2 = json.loads(second.content.decode("utf-8"))
        ids_2 = [item["pet_id"] for item in page_2["data"]["items"]]

        combined_ids = ids_1 + ids_2

        self.assertTrue(set(ids_1).isdisjoint(ids_2))
        self.assertTrue(
            {str(normal_1.pet_id), str(normal_2.pet_id)}.intersection(combined_ids),
            "Expected at least one normal pet across the first two pages.",
        )
        self.assertTrue(
            {str(boosted_1.pet_id), str(boosted_2.pet_id), str(boosted_3.pet_id)}.intersection(combined_ids),
            "Expected at least one boosted pet across the first two pages.",
        )

    def test_feed_excludes_interested_pets(self):
        # Create interest for this user+pet
        Interest.objects.create(
            user=self.user,
            pet=self.pet,
            notification_status=Interest.NotificationStatus.SENT,
        )

        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.get("/api/v1/pets?limit=10")
        self.assertEqual(resp.status_code, 200)

        payload = json.loads(resp.content.decode("utf-8"))
        self.assertTrue(payload["ok"])

        items = payload["data"]["items"]
        ids = [i["pet_id"] for i in items]

        # liked pets do not appear in feed
        self.assertNotIn(str(self.pet.pet_id), ids)



    def test_ranking_boost_affects_feed_order(self):
        now = timezone.now()

        # Newer pet, no risk
        p_new = Pet.objects.create(
            source="TEST",
            external_id="new",
            organization=self.org,
            name="New",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=now,
            photos=[],
            ai_description="x",
            temperament_tags=[],
        )

        # Slightly older pet but long-stay boost should push it above
        p_old = Pet.objects.create(
            source="TEST",
            external_id="old",
            organization=self.org,
            name="Old",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=now - timezone.timedelta(hours=6),
            photos=[],
            ai_description="x",
            temperament_tags=[],
        )
        RiskClassification.objects.create(pet=p_old, is_long_stay=True)

        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.get("/api/v1/pets?limit=10")
        self.assertEqual(resp.status_code, 200)

        payload = json.loads(resp.content.decode("utf-8"))
        self.assertTrue(payload["ok"])

        items = payload["data"]["items"]
        self.assertIn("why_shown", items[0])
        self.assertIn("LONG_STAY_BOOST", items[0]["why_shown"])

        # Top item should be boosted old pet
        self.assertEqual(items[0]["pet_id"], str(p_old.pet_id))

    def test_feed_serializer_reuses_loaded_related_data(self):
        RiskClassification.objects.create(pet=self.pet, is_long_stay=True)

        pets, _ = PetFeedService.get_feed(self.user, cursor=None, limit=10)

        with CaptureQueriesContext(connection) as captured:
            data = PetFeedItemSerializer(
                pets,
                many=True,
                context={"interest_map": {}},
            ).data

        self.assertGreater(len(data), 0)
        self.assertEqual(len(captured), 0)

    @override_settings(WOOFER_AI_PUBLIC_READ_ENABLED=True)
    def test_feed_exposes_approved_ai_enrichment_when_public_read_enabled(self):
        self.pet.raw_description = (
            "Pet 1 settles in quickly and loves a steady routine. Quiet evenings are a favorite."
        )
        self.pet.save(update_fields=["raw_description"])
        PetAIEnrichment.objects.create(
            pet=self.pet,
            provider=PetAIEnrichment.Provider.OPENAI,
            model_name="gpt-5.4-mini",
            prompt_version="beta-17.2-v1",
            source_hash=PetAIEnrichmentService.source_hash_for_pet(self.pet),
            generation_status=PetAIEnrichment.GenerationStatus.GENERATED,
            review_status=PetAIEnrichment.ReviewStatus.APPROVED,
            summary="I settle in quickly, love a steady routine, and feel most at home when evenings stay calm and cozy.",
            fit_signals=[{"label": "Gentle energy", "kind": "strength"}],
            generated_at=timezone.now(),
        )

        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.get("/api/v1/pets?limit=10")
        self.assertEqual(resp.status_code, 200)

        payload = json.loads(resp.content.decode("utf-8"))
        self.assertEqual(
            payload["data"]["items"][0]["ai_enrichment"]["summary"],
            "I settle in quickly, love a steady routine, and feel most at home when evenings stay calm and cozy.",
        )
        self.assertEqual(
            payload["data"]["items"][0]["display"]["summary"],
            "I settle in quickly, love a steady routine, and feel most at home when evenings stay calm and cozy.",
        )

    @override_settings(WOOFER_AI_PUBLIC_READ_ENABLED=True)
    def test_feed_hides_stale_ai_enrichment_even_when_approved(self):
        PetAIEnrichment.objects.create(
            pet=self.pet,
            provider=PetAIEnrichment.Provider.OPENAI,
            model_name="gpt-5.4-mini",
            prompt_version="beta-17.2-v1",
            source_hash="abc123",
            generation_status=PetAIEnrichment.GenerationStatus.GENERATED,
            review_status=PetAIEnrichment.ReviewStatus.APPROVED,
            summary="Pet 1 looks steady and easygoing from the available notes.",
            fit_signals=[{"label": "Gentle energy", "kind": "strength"}],
            generated_at=timezone.now(),
        )

        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.get("/api/v1/pets?limit=10")
        self.assertEqual(resp.status_code, 200)

        payload = json.loads(resp.content.decode("utf-8"))
        self.assertIsNone(payload["data"]["items"][0]["ai_enrichment"])

    def test_feed_serializer_returns_clean_card_display_and_deduped_photos(self):
        self.pet.ai_description = "A pup with their own vibe. Ready to meet a new sidekick."
        self.pet.raw_description = "Pet 1 settles in quickly and loves a steady routine. Quiet evenings are a favorite."
        self.pet.photos = [
            "https://images.example.org/pets/p1.jpg?width=100#thumb",
            "https://images.example.org/pets/p1.jpg?width=800",
        ]
        self.pet.size = "M"
        self.pet.age_group = "ADULT"
        self.pet.save(
            update_fields=["ai_description", "raw_description", "photos", "size", "age_group"]
        )

        data = PetFeedItemSerializer([self.pet], many=True, context={"interest_map": {}}).data

        self.assertEqual(data[0]["display"]["summary"], "I settle in quickly and love a steady routine.")
        self.assertEqual(data[0]["display"]["size_label"], "Medium")
        self.assertEqual(data[0]["display"]["age_label"], "Adult")
        self.assertEqual(data[0]["photos"], ["https://images.example.org/pets/p1.jpg?width=100"])

    def test_feed_serializer_prefers_approved_cover_photo_when_available(self):
        self.pet.photos = [
            "https://images.example.org/pets/p1.jpg?width=100",
            "https://images.example.org/pets/p2.jpg?width=100",
            "https://images.example.org/pets/p3.jpg?width=100",
        ]
        self.pet.save(update_fields=["photos"])
        PetPhotoIntelligence.objects.create(
            pet=self.pet,
            provider=PetPhotoIntelligence.Provider.OPENAI,
            model_name="gpt-5.4-mini",
            prompt_version=PetPhotoIntelligenceService.PROMPT_VERSION,
            source_hash=PetPhotoIntelligenceService.source_hash_for_pet(self.pet),
            generation_status=PetPhotoIntelligence.GenerationStatus.GENERATED,
            review_status=PetPhotoIntelligence.ReviewStatus.APPROVED,
            image_count=3,
            recommended_cover_index=2,
            photo_reviews=[
                {
                    "index": 2,
                    "url": "https://images.example.org/pets/p3.jpg?width=100",
                    "caption": "Best cover",
                    "quality_flags": [],
                }
            ],
            generated_at=timezone.now(),
        )

        data = PetFeedItemSerializer([self.pet], many=True, context={"interest_map": {}}).data

        self.assertEqual(
            data[0]["photos"],
            [
                "https://images.example.org/pets/p3.jpg?width=100",
                "https://images.example.org/pets/p1.jpg?width=100",
                "https://images.example.org/pets/p2.jpg?width=100",
            ],
        )

    @override_settings(WOOFER_FEED_MAX_CANDIDATES=2)
    def test_feed_candidate_cap_never_underfills_requested_page(self):
        now = timezone.now()
        for i in range(6):
            Pet.objects.create(
                source="TEST",
                external_id=f"cap-{i}",
                organization=self.org,
                name=f"Cap Pet {i}",
                species=Pet.Species.DOG,
                status=Pet.Status.ACTIVE,
                listed_at=now - timezone.timedelta(minutes=i),
                photos=[],
                ai_description="x",
                temperament_tags=[],
            )

        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.get("/api/v1/pets?limit=5")
        self.assertEqual(resp.status_code, 200)

        payload = json.loads(resp.content.decode("utf-8"))
        self.assertTrue(payload["ok"])
        self.assertEqual(len(payload["data"]["items"]), 5)

    def test_feed_applies_species_size_and_age_preferences(self):
        now = timezone.now()
        matching_pet = Pet.objects.create(
            source="TEST",
            external_id="cat-match",
            organization=self.org,
            name="Cat Match",
            species=Pet.Species.CAT,
            age_group="ADULT",
            size="S",
            status=Pet.Status.ACTIVE,
            listed_at=now - timezone.timedelta(minutes=5),
            photos=[],
            ai_description="x",
            temperament_tags=[],
        )
        Pet.objects.create(
            source="TEST",
            external_id="dog-miss",
            organization=self.org,
            name="Dog Miss",
            species=Pet.Species.DOG,
            age_group="ADULT",
            size="S",
            status=Pet.Status.ACTIVE,
            listed_at=now - timezone.timedelta(minutes=4),
            photos=[],
            ai_description="x",
            temperament_tags=[],
        )
        Pet.objects.create(
            source="TEST",
            external_id="cat-size-miss",
            organization=self.org,
            name="Cat Size Miss",
            species=Pet.Species.CAT,
            age_group="ADULT",
            size="L",
            status=Pet.Status.ACTIVE,
            listed_at=now - timezone.timedelta(minutes=3),
            photos=[],
            ai_description="x",
            temperament_tags=[],
        )
        Pet.objects.create(
            source="TEST",
            external_id="cat-age-miss",
            organization=self.org,
            name="Cat Age Miss",
            species=Pet.Species.CAT,
            age_group="YOUNG",
            size="S",
            status=Pet.Status.ACTIVE,
            listed_at=now - timezone.timedelta(minutes=2),
            photos=[],
            ai_description="x",
            temperament_tags=[],
        )

        profile, _ = AdopterProfile.objects.get_or_create(user=self.user)
        profile.preferences = {
            "preferred_species": ["CAT"],
            "preferred_sizes": ["S"],
            "preferred_age_groups": ["ADULT"],
        }
        profile.save(update_fields=["preferences"])

        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.get("/api/v1/pets?limit=10")
        self.assertEqual(resp.status_code, 200)

        payload = json.loads(resp.content.decode("utf-8"))
        self.assertTrue(payload["ok"])
        items = payload["data"]["items"]

        self.assertEqual([item["pet_id"] for item in items], [str(matching_pet.pet_id)])
        self.assertEqual(items[0]["species"], "CAT")

    def test_feed_limits_results_to_greater_los_angeles_launch_market(self):
        local_org = Organization.objects.create(
            source="TEST",
            source_org_id="la-local-org",
            name="Local Org",
            location="Placentia, CA",
            is_active=True,
        )
        remote_org = Organization.objects.create(
            source="TEST",
            source_org_id="la-remote-org",
            name="Remote Org",
            location="San Diego, CA",
            is_active=True,
        )
        local_pet = Pet.objects.create(
            source="TEST",
            external_id="la-local-pet",
            organization=local_org,
            name="Local Pet",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now(),
            photos=[],
            ai_description="x",
            temperament_tags=[],
        )
        remote_pet = Pet.objects.create(
            source="TEST",
            external_id="la-remote-pet",
            organization=remote_org,
            name="Remote Pet",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now() - timezone.timedelta(minutes=1),
            photos=[],
            ai_description="x",
            temperament_tags=[],
        )

        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.get("/api/v1/pets?limit=10")
        self.assertEqual(resp.status_code, 200)

        payload = json.loads(resp.content.decode("utf-8"))
        items = payload["data"]["items"]
        ids = [item["pet_id"] for item in items]

        self.assertIn(str(local_pet.pet_id), ids)
        self.assertNotIn(str(remote_pet.pet_id), ids)

    def test_feed_mode_newest_prioritizes_recency(self):
        now = timezone.now()
        recent_pet = Pet.objects.create(
            source="TEST",
            external_id="recent",
            organization=self.org,
            name="Recent Pet",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=now,
            photos=[],
            ai_description="x",
            temperament_tags=[],
        )
        older_boosted_pet = Pet.objects.create(
            source="TEST",
            external_id="older-boosted",
            organization=self.org,
            name="Older Boosted Pet",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=now - timezone.timedelta(days=3),
            photos=[],
            ai_description="x",
            temperament_tags=[],
        )
        RiskClassification.objects.create(pet=older_boosted_pet, is_long_stay=True)

        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.get("/api/v1/pets?limit=10&mode=newest")
        self.assertEqual(resp.status_code, 200)

        payload = json.loads(resp.content.decode("utf-8"))
        self.assertEqual(payload["data"]["mode"], "newest")
        self.assertEqual(payload["data"]["items"][0]["pet_id"], str(recent_pet.pet_id))

    def test_feed_mode_overlooked_returns_boosted_pets_first(self):
        now = timezone.now()
        boosted_pet = Pet.objects.create(
            source="TEST",
            external_id="boosted-overlooked",
            organization=self.org,
            name="Boosted Overlooked Pet",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=now,
            photos=[],
            ai_description="x",
            temperament_tags=[],
        )
        normal_pet = Pet.objects.create(
            source="TEST",
            external_id="normal-overlooked",
            organization=self.org,
            name="Normal Pet",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=now - timezone.timedelta(minutes=1),
            photos=[],
            ai_description="x",
            temperament_tags=[],
        )
        RiskClassification.objects.create(pet=boosted_pet, is_long_stay=True)

        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.get("/api/v1/pets?limit=10&mode=overlooked")
        self.assertEqual(resp.status_code, 200)

        payload = json.loads(resp.content.decode("utf-8"))
        items = payload["data"]["items"]
        self.assertEqual(payload["data"]["mode"], "overlooked")
        self.assertEqual([item["pet_id"] for item in items], [str(boosted_pet.pet_id)])
        self.assertNotIn(str(normal_pet.pet_id), [item["pet_id"] for item in items])

    @override_settings(WOOFER_ACTIVE_MARKET="ALL")
    @patch("adoption.services.zip_geo_service.ZipGeoService.lookup")
    def test_feed_mode_nearby_orders_by_distance(self, mock_lookup):
        mock_lookup.return_value = {"lat": 34.0522, "lon": -118.2437}
        profile, _ = AdopterProfile.objects.get_or_create(user=self.user)
        profile.home_postal_code = "90012"
        profile.preferences = {}
        profile.save(update_fields=["home_postal_code", "preferences"])

        near_org = Organization.objects.create(
            source="TEST",
            source_org_id="near-org",
            name="Near Org",
            location="Near",
            is_active=True,
            latitude=34.0524,
            longitude=-118.2439,
        )
        far_org = Organization.objects.create(
            source="TEST",
            source_org_id="far-org",
            name="Far Org",
            location="Far",
            is_active=True,
            latitude=36.1699,
            longitude=-115.1398,
        )
        near_pet = Pet.objects.create(
            source="TEST",
            external_id="near-pet",
            organization=near_org,
            name="Near Pet",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now() - timezone.timedelta(hours=2),
            photos=[],
            ai_description="x",
            temperament_tags=[],
        )
        far_pet = Pet.objects.create(
            source="TEST",
            external_id="far-pet",
            organization=far_org,
            name="Far Pet",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now(),
            photos=[],
            ai_description="x",
            temperament_tags=[],
        )

        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.get("/api/v1/pets?limit=10&mode=nearby")
        self.assertEqual(resp.status_code, 200)

        payload = json.loads(resp.content.decode("utf-8"))
        items = payload["data"]["items"]
        self.assertEqual(payload["data"]["mode"], "nearby")
        self.assertEqual(items[0]["pet_id"], str(near_pet.pet_id))
        self.assertIn(str(far_pet.pet_id), [item["pet_id"] for item in items])

    def test_feed_mode_invalid_value_returns_400(self):
        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.get("/api/v1/pets?mode=chaos")
        self.assertEqual(resp.status_code, 400)

        payload = json.loads(resp.content.decode("utf-8"))
        self.assertFalse(payload["ok"])
        self.assertIn("mode", payload["error"]["details"])

    def test_feed_excludes_held_and_alt_usage_listings(self):
        held_pet = Pet.objects.create(
            source="TEST",
            external_id="held-1",
            organization=self.org,
            name="Held Pet",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            publish_state=Pet.PublishState.HELD,
            listing_kind=Pet.ListingKind.INCOMPLETE,
            listed_at=timezone.now(),
            photos=[],
            ai_description="x",
            temperament_tags=[],
        )
        alt_pet = Pet.objects.create(
            source="TEST",
            external_id="alt-1",
            organization=self.org,
            name="Foster Appeal",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            publish_state=Pet.PublishState.ALT_USAGE,
            listing_kind=Pet.ListingKind.FOSTER_APPEAL,
            listed_at=timezone.now(),
            photos=["https://example.com/foster.jpg"],
            ai_description="x",
            temperament_tags=[],
        )

        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.get("/api/v1/pets?limit=10")
        self.assertEqual(resp.status_code, 200)

        payload = json.loads(resp.content.decode("utf-8"))
        ids = [item["pet_id"] for item in payload["data"]["items"]]
        self.assertNotIn(str(held_pet.pet_id), ids)
        self.assertNotIn(str(alt_pet.pet_id), ids)
