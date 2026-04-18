import json
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient
from accounts.models import User
from adoption.api.serializers.pets_detail import PetDetailSerializer
from adoption.models import Organization, Pet, PetAIEnrichment
from django.utils import timezone
from adoption.models import RiskClassification
from adoption.services.pet_ai_enrichment_service import PetAIEnrichmentService
import uuid

class PetDetailTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="u", password="pass1234")
        self.org = Organization.objects.create(
            source="TEST",
            source_org_id="org1",
            name="Test Org",
            contact_email="o@example.com",
            location="LA",
            adoption_process="Submit the form and complete a meet-and-greet.",
            adoption_url="https://example.org/adopt",
            meet_pets="Meet pets by appointment.",
            is_common_application_accepted=True,
            is_active=True,
        )
        self.pet = Pet.objects.create(
            source="TEST",
            external_id="p1",
            organization=self.org,
            name="CHAMPION",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now(),
            photos=[],
            raw_description=(
                "Champion is a calm companion who loves quiet walks. "
                "Applications are found on our website. "
                "A home visit requirement applies."
            ),
            ai_description="A pup with their own vibe. Ready to meet a new sidekick.",
            temperament_tags=["CALM"],
            special_needs_flags=[],
            breed_primary="GERMAN SHEPHERD",
            adoption_fee="$180",
            adoption_requirements=["Requires a yard", "Good with kids"],
        )
        RiskClassification.objects.create(pet=self.pet, is_long_stay=True)

    def test_detail_returns_enveloped_pet(self):
        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.get(f"/api/v1/pets/{self.pet.pet_id}")
        self.assertEqual(resp.status_code, 200)

        payload = json.loads(resp.content.decode("utf-8"))
        self.assertTrue(payload["ok"])

        data = payload["data"]
        self.assertEqual(data["pet_id"], str(self.pet.pet_id))
        self.assertEqual(data["name"], "CHAMPION")
        self.assertIn("organization", data)
        self.assertEqual(data["organization"]["name"], "Test Org")
        self.assertEqual(data["adoption"]["fee"], "$180")
        self.assertEqual(data["adoption"]["requirements"], ["Requires a yard", "Good with kids"])
        self.assertTrue(data["adoption"]["common_application_accepted"])
        self.assertIn("why_shown", data)
        self.assertIn("LONG_STAY_BOOST", data["why_shown"])
        self.assertEqual(
            data["display"]["summary"],
            "Still waiting for the right home. Champion is a calm companion who loves quiet walks.",
        )
        self.assertIsNone(data["ai_enrichment"])
        self.assertEqual(data["display"]["breed_label"], "German Shepherd")
        self.assertEqual(data["display"]["description_paragraphs"], [])
        self.assertEqual(
            data["adoption"]["process_paragraphs"],
            [
                "Submit the form and complete a meet-and-greet.",
                "Applications are found on our website. A home visit requirement applies.",
            ],
        )

    def test_detail_404_is_enveloped_error(self):
        client = APIClient()
        client.force_authenticate(user=self.user)

        missing_id = uuid.uuid4()
        resp = client.get(f"/api/v1/pets/{missing_id}")
        self.assertEqual(resp.status_code, 404)

        payload = json.loads(resp.content.decode("utf-8"))
        self.assertIn("ok", payload)
        self.assertFalse(payload["ok"])
        self.assertIn("error", payload)
        self.assertIn("request_id", payload)
        self.assertIn("timestamp", payload)

    def test_detail_hides_held_listing(self):
        self.pet.publish_state = Pet.PublishState.HELD
        self.pet.listing_kind = Pet.ListingKind.INCOMPLETE
        self.pet.save(update_fields=["publish_state", "listing_kind"])

        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.get(f"/api/v1/pets/{self.pet.pet_id}")
        self.assertEqual(resp.status_code, 404)

    def test_detail_hides_pet_outside_launch_market(self):
        remote_org = Organization.objects.create(
            source="TEST",
            source_org_id="org-remote",
            name="Remote Org",
            contact_email="remote@example.com",
            location="San Diego, CA",
            is_active=True,
        )
        remote_pet = Pet.objects.create(
            source="TEST",
            external_id="p-remote",
            organization=remote_org,
            name="Remote Pet",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now(),
            photos=[],
            raw_description="Remote pet description.",
            ai_description="Remote pet AI.",
            temperament_tags=[],
            special_needs_flags=[],
        )

        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.get(f"/api/v1/pets/{remote_pet.pet_id}")
        self.assertEqual(resp.status_code, 404)

    def test_detail_serializer_uses_selected_related_data(self):
        pet = Pet.objects.select_related("organization", "risk", "ai_enrichment").get(pet_id=self.pet.pet_id)

        with CaptureQueriesContext(connection) as captured:
            data = PetDetailSerializer(pet).data

        self.assertEqual(data["pet_id"], str(self.pet.pet_id))
        self.assertIn("display", data)
        self.assertEqual(len(captured), 0)

    def test_detail_returns_fallback_note_for_short_profile(self):
        blank_org = Organization.objects.create(
            source="TEST",
            source_org_id="org2",
            name="Second Org",
            contact_email="second@example.com",
            location="LA",
            is_active=True,
        )
        short_pet = Pet.objects.create(
            source="TEST",
            external_id="p-short",
            organization=blank_org,
            name="Nancy",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now(),
            photos=["https://example.org/nancy.jpg"],
            raw_description="Very fun and affectionate! Would love a forever home!",
            ai_description="A pup with their own vibe. Ready to meet a new sidekick.",
            temperament_tags=[],
            special_needs_flags=[],
        )

        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.get(f"/api/v1/pets/{short_pet.pet_id}")
        self.assertEqual(resp.status_code, 200)

        payload = json.loads(resp.content.decode("utf-8"))
        data = payload["data"]
        self.assertEqual(
            data["display"]["detail_note"],
            "This rescue shared a shorter profile for now, so Woofer is leading with the clearest details available.",
        )
        self.assertEqual(data["display"]["description_paragraphs"], [])
        self.assertFalse(data["adoption"]["has_provider_process"])

    @override_settings(WOOFER_AI_PUBLIC_READ_ENABLED=True)
    def test_detail_exposes_approved_ai_enrichment_when_public_read_enabled(self):
        PetAIEnrichment.objects.create(
            pet=self.pet,
            provider=PetAIEnrichment.Provider.OPENAI,
            model_name="gpt-5.4-mini",
            prompt_version="beta-17.2-v1",
            source_hash=PetAIEnrichmentService.source_hash_for_pet(self.pet),
            generation_status=PetAIEnrichment.GenerationStatus.GENERATED,
            review_status=PetAIEnrichment.ReviewStatus.APPROVED,
            summary="Champion seems calm and steady from the rescue's notes.",
            detail_story="Hi, I'm Champion.\n\nI love a calm walk and a steady routine.",
            fit_signals=[{"label": "Quiet routine", "kind": "strength"}],
            generated_at=timezone.now(),
        )

        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.get(f"/api/v1/pets/{self.pet.pet_id}")
        self.assertEqual(resp.status_code, 200)

        payload = json.loads(resp.content.decode("utf-8"))
        self.assertEqual(
            payload["data"]["ai_enrichment"]["fit_signals"],
            [{"label": "Quiet routine", "kind": "strength"}],
        )
        self.assertEqual(
            payload["data"]["ai_enrichment"]["detail_story"],
            "Hi, I'm Champion.\n\nI love a calm walk and a steady routine.",
        )

    @override_settings(WOOFER_AI_PUBLIC_READ_ENABLED=True)
    def test_detail_hides_stale_ai_enrichment_even_when_approved(self):
        PetAIEnrichment.objects.create(
            pet=self.pet,
            provider=PetAIEnrichment.Provider.OPENAI,
            model_name="gpt-5.4-mini",
            prompt_version="beta-17.2-v1",
            source_hash="abc123",
            generation_status=PetAIEnrichment.GenerationStatus.GENERATED,
            review_status=PetAIEnrichment.ReviewStatus.APPROVED,
            summary="Champion seems calm and steady from the rescue's notes.",
            fit_signals=[{"label": "Quiet routine", "kind": "strength"}],
            generated_at=timezone.now(),
        )

        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.get(f"/api/v1/pets/{self.pet.pet_id}")
        self.assertEqual(resp.status_code, 200)

        payload = json.loads(resp.content.decode("utf-8"))
        self.assertIsNone(payload["data"]["ai_enrichment"])
