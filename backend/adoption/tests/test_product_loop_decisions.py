import json
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from django.contrib.auth import get_user_model
from adoption.models import AdopterProfile, Organization, Pet

User = get_user_model()


class ProductLoopDecisionTests(TestCase):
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

        self.pet_a = Pet.objects.create(
            source="TEST",
            external_id="a",
            organization=self.org,
            name="Pet A",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now(),
            photos=[],
            raw_description="",
            temperament_tags=[],
        )
        self.pet_b = Pet.objects.create(
            source="TEST",
            external_id="b",
            organization=self.org,
            name="Pet B",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now(),
            photos=[],
            raw_description="",
            temperament_tags=[],
        )

        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def _mark_user_verified(self):
        profile, _ = AdopterProfile.objects.get_or_create(user=self.user)
        profile.id_verification_status = AdopterProfile.VerificationStatus.VERIFIED
        profile.save(update_fields=["id_verification_status"])

    def _get_feed_ids(self, limit=10):
        resp = self.client.get(f"/api/v1/pets?limit={limit}")
        self.assertEqual(resp.status_code, 200)
        payload = json.loads(resp.content.decode("utf-8"))
        self.assertTrue(payload["ok"])
        items = payload["data"]["items"]
        return [it["pet_id"] for it in items]

    def test_feed_excludes_liked_pets(self):
        # Like pet A
        resp = self.client.post(f"/api/v1/pets/{self.pet_a.pet_id}/interest")
        self.assertEqual(resp.status_code, 200)

        ids = self._get_feed_ids(limit=10)
        self.assertNotIn(str(self.pet_a.pet_id), ids)

    def test_feed_excludes_applied_pets(self):
        self._mark_user_verified()
        # Apply pet A
        resp = self.client.post(f"/api/v1/pets/{self.pet_a.pet_id}/apply", data={}, format="json")
        self.assertEqual(resp.status_code, 200)

        ids = self._get_feed_ids(limit=10)
        self.assertNotIn(str(self.pet_a.pet_id), ids)

    def test_feed_keeps_unliked_unapplied_pets_visible(self):
        ids = self._get_feed_ids(limit=10)

        self.assertIn(str(self.pet_a.pet_id), ids)
        self.assertIn(str(self.pet_b.pet_id), ids)

