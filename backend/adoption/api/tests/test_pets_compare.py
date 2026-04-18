import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from adoption.models import Organization, Pet, RiskClassification

User = get_user_model()


class PetsCompareTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="compare-user", password="pass1234")
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.org = Organization.objects.create(
            source="TEST",
            source_org_id="compare-org",
            name="Compare Org",
            location="Los Angeles, CA",
            is_active=True,
        )
        self.pet_1 = Pet.objects.create(
            source="TEST",
            external_id="compare-1",
            organization=self.org,
            name="Maple",
            species=Pet.Species.DOG,
            age_group="ADULT",
            size="M",
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now(),
            photos=[],
            ai_description="Steady and affectionate.",
            temperament_tags=["gentle"],
        )
        self.pet_2 = Pet.objects.create(
            source="TEST",
            external_id="compare-2",
            organization=self.org,
            name="Juniper",
            species=Pet.Species.CAT,
            age_group="YOUNG",
            size="S",
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now(),
            photos=[],
            ai_description="Curious and playful.",
            temperament_tags=["playful"],
        )
        RiskClassification.objects.create(pet=self.pet_1, is_long_stay=True)

    def test_compare_returns_requested_pets_in_order(self):
        self.pet_1.sex = "MALE"
        self.pet_1.breed_primary = "AUSTRALIAN CATTLE DOG/BLUE HEELER"
        self.pet_1.ai_description = "A pup with their own vibe. Ready to meet a new sidekick."
        self.pet_1.raw_description = "Maple keeps a steady pace and settles quickly in calm routines."
        self.pet_1.save(update_fields=["sex", "breed_primary", "ai_description", "raw_description"])

        resp = self.client.get(
            f"/api/v1/pets/compare?pet_id={self.pet_2.pet_id}&pet_id={self.pet_1.pet_id}"
        )
        self.assertEqual(resp.status_code, 200)

        payload = json.loads(resp.content.decode("utf-8"))
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["count"], 2)
        self.assertEqual(
            [item["pet_id"] for item in payload["data"]["items"]],
            [str(self.pet_2.pet_id), str(self.pet_1.pet_id)],
        )
        self.assertIn("LONG_STAY_BOOST", payload["data"]["items"][1]["why_shown"])
        self.assertEqual(payload["data"]["items"][1]["display"]["sex_label"], "Male")
        self.assertEqual(
            payload["data"]["items"][1]["display"]["breed_label"],
            "Australian Cattle Dog / Blue Heeler",
        )
        self.assertEqual(
            payload["data"]["items"][1]["display"]["summary"],
            "I've been waiting for the right home. I keep a steady pace and settle quickly in calm routines.",
        )

    def test_compare_requires_at_least_two_ids(self):
        resp = self.client.get(f"/api/v1/pets/compare?pet_id={self.pet_1.pet_id}")
        self.assertEqual(resp.status_code, 400)

        payload = json.loads(resp.content.decode("utf-8"))
        self.assertFalse(payload["ok"])
        self.assertIn("pet_id", payload["error"]["details"])

    def test_compare_rejects_unknown_pet_id(self):
        resp = self.client.get(
            f"/api/v1/pets/compare?pet_id={self.pet_1.pet_id}&pet_id=00000000-0000-0000-0000-000000000000"
        )
        self.assertEqual(resp.status_code, 400)

        payload = json.loads(resp.content.decode("utf-8"))
        self.assertFalse(payload["ok"])
        self.assertIn("Unknown pet_id values", payload["error"]["details"]["pet_id"])

    def test_compare_rejects_held_listing(self):
        self.pet_2.publish_state = Pet.PublishState.HELD
        self.pet_2.listing_kind = Pet.ListingKind.INCOMPLETE
        self.pet_2.save(update_fields=["publish_state", "listing_kind"])

        resp = self.client.get(
            f"/api/v1/pets/compare?pet_id={self.pet_1.pet_id}&pet_id={self.pet_2.pet_id}"
        )
        self.assertEqual(resp.status_code, 400)

        payload = json.loads(resp.content.decode("utf-8"))
        self.assertFalse(payload["ok"])
        self.assertIn(str(self.pet_2.pet_id), payload["error"]["details"]["pet_id"])
