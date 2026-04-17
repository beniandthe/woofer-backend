import json
from django.test import TestCase
from rest_framework.test import APIClient
from accounts.models import User
from adoption.models import Organization, Pet, AdopterProfile, Application
from django.utils import timezone

class ApplicationsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="u", password="pass1234")

        self.org1 = Organization.objects.create(
            source="TEST",
            source_org_id="org1",
            name="Org 1",
            contact_email="o1@example.com",
            location="LA",
            is_active=True,
        )
        self.org2 = Organization.objects.create(
            source="TEST",
            source_org_id="org2",
            name="Org 2",
            contact_email="o2@example.com",
            location="LA",
            is_active=True,
        )
        self.pet = Pet.objects.create(
            source="TEST",
            external_id="p1",
            organization=self.org1,
            name="Pet 1",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now(),
            photos=[],
            ai_description="ai",
            temperament_tags=[],
        )

    def _mark_user_verified(self):
        profile, _ = AdopterProfile.objects.get_or_create(user=self.user)
        profile.id_verification_status = AdopterProfile.VerificationStatus.VERIFIED
        profile.save(update_fields=["id_verification_status"])

    def test_create_application_is_enveloped_and_idempotent(self):
        self._mark_user_verified()
        client = APIClient()
        client.force_authenticate(user=self.user)

        body = {
            "organization_id": str(self.org1.organization_id),  
            "payload": {"field": "value"},
        }

        resp1 = client.post(f"/api/v1/pets/{self.pet.pet_id}/apply", body, format="json")
        self.assertEqual(resp1.status_code, 200)
        p1 = json.loads(resp1.content.decode("utf-8"))
        self.assertTrue(p1["ok"])
        app_id_1 = p1["data"]["application_id"]

        resp2 = client.post(f"/api/v1/pets/{self.pet.pet_id}/apply", body, format="json")
        self.assertEqual(resp2.status_code, 200)
        p2 = json.loads(resp2.content.decode("utf-8"))
        self.assertTrue(p2["ok"])
        app_id_2 = p2["data"]["application_id"]

        self.assertEqual(app_id_1, app_id_2)

    def test_application_rejects_org_mismatch(self):
        self._mark_user_verified()
        client = APIClient()
        client.force_authenticate(user=self.user)

        body = {
            "organization_id": str(self.org2.organization_id),  # mismatch
            "payload": {"field": "value"},
        }

        resp = client.post(f"/api/v1/pets/{self.pet.pet_id}/apply", body, format="json")
        self.assertEqual(resp.status_code, 400)
        payload = json.loads(resp.content.decode("utf-8"))
        self.assertFalse(payload["ok"])
        self.assertIn("error", payload)
        # details should include the serializer/validation error payload
        self.assertIn("details", payload["error"])

    def test_application_rejects_message_longer_than_1000_chars(self):
        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.post(
            f"/api/v1/pets/{self.pet.pet_id}/apply",
            {"message": "x" * 1001, "payload": {}},
            format="json",
        )

        self.assertEqual(resp.status_code, 400)
        payload = json.loads(resp.content.decode("utf-8"))
        self.assertFalse(payload["ok"])
        self.assertIn("message", payload["error"]["details"])

    def test_application_rejects_held_listing(self):
        self.pet.publish_state = Pet.PublishState.HELD
        self.pet.listing_kind = Pet.ListingKind.INCOMPLETE
        self.pet.save(update_fields=["publish_state", "listing_kind"])

        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.post(
            f"/api/v1/pets/{self.pet.pet_id}/apply",
            {"payload": {"field": "value"}},
            format="json",
        )

        self.assertEqual(resp.status_code, 404)

    def test_application_rejects_user_without_verified_identity(self):
        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.post(
            f"/api/v1/pets/{self.pet.pet_id}/apply",
            {"payload": {}},
            format="json",
        )

        self.assertEqual(resp.status_code, 400)
        payload = json.loads(resp.content.decode("utf-8"))
        self.assertIn("verification", payload["error"]["details"])

    def test_org_review_link_marks_application_under_review(self):
        self._mark_user_verified()
        client = APIClient()
        client.force_authenticate(user=self.user)
        create = client.post(
            f"/api/v1/pets/{self.pet.pet_id}/apply",
            {"payload": {}},
            format="json",
        )
        self.assertEqual(create.status_code, 200)
        application_id = json.loads(create.content.decode("utf-8"))["data"]["application_id"]

        application = Application.objects.get(application_id=application_id)
        review = self.client.get(
            f"/api/v1/applications/{application.application_id}/review/under-review"
        )

        self.assertEqual(review.status_code, 200)
        application.refresh_from_db()
        self.assertEqual(application.organization_review_status, Application.OrganizationReviewStatus.UNDER_REVIEW)
