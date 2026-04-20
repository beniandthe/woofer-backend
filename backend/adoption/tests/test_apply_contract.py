import json
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile

from adoption.models import AdopterProfile, AdopterVerificationAsset, Application, Organization, Pet

User = get_user_model()


class ApplyContractTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="u", password="pass1234")

        self.org = Organization.objects.create(
            source="TEST",
            source_org_id="org1",
            name="Test Org",
            contact_email="o@example.com",
            location="LA",
            postal_code="90012",
            adoption_process="Complete the application and meet the pet.",
            adoption_url="https://example.org/adopt",
            meet_pets="Meet pets after approval.",
            is_common_application_accepted=True,
            is_active=True,
        )

        self.pet = Pet.objects.create(
            source="TEST",
            external_id="p1",
            organization=self.org,
            name="Pet 1",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now(),
            photos=[],
            raw_description="raw",
            ai_description="ai",
            temperament_tags=[],
            apply_url="https://example.org/apply",
            apply_hint="Complete the form",
            adoption_fee="$195",
            adoption_requirements=["Requires a yard"],
        )

    def _create_pet(self, external_id):
        return Pet.objects.create(
            source="TEST",
            external_id=external_id,
            organization=self.org,
            name=f"Pet {external_id}",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now(),
            photos=[],
            raw_description="raw",
            ai_description="ai",
            temperament_tags=[],
            apply_url="https://example.org/apply",
            apply_hint="Complete the form",
            adoption_fee="$195",
            adoption_requirements=["Requires a yard"],
        )

    def _mark_user_application_ready(self):
        profile, _ = AdopterProfile.objects.get_or_create(user=self.user)
        self.user.first_name = "Amy"
        self.user.last_name = "Rivera"
        self.user.email = "amy@example.com"
        self.user.save(update_fields=["first_name", "last_name", "email"])
        profile.phone_number = "206-555-0102"
        profile.address_line_1 = "123 Main St"
        profile.city = "Los Angeles"
        profile.state_region = "CA"
        profile.home_postal_code = "90012"
        profile.housing_status = AdopterProfile.HousingStatus.OWN
        profile.work_schedule = AdopterProfile.WorkSchedule.REMOTE
        profile.save(
            update_fields=[
                "phone_number",
                "address_line_1",
                "city",
                "state_region",
                "home_postal_code",
                "housing_status",
                "work_schedule",
                "updated_at",
            ]
        )
        AdopterVerificationAsset.objects.create(
            profile=profile,
            kind=AdopterVerificationAsset.Kind.RESIDENCE_PROOF,
            file=SimpleUploadedFile("lease.pdf", b"lease", content_type="application/pdf"),
            original_name="lease.pdf",
            content_type="application/pdf",
        )
        AdopterVerificationAsset.objects.create(
            profile=profile,
            kind=AdopterVerificationAsset.Kind.HOME_PHOTO,
            file=SimpleUploadedFile("living-room.jpg", b"jpg", content_type="image/jpeg"),
            original_name="living-room.jpg",
            content_type="image/jpeg",
        )

    def test_apply_response_is_enveloped_and_has_required_fields(self):
        self._mark_user_application_ready()
        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.post(
            f"/api/v1/pets/{self.pet.pet_id}/apply",
            data={"message": "I have experience with senior dogs.", "payload": {}},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)

        # parse JSON from resp.content to avoid DRF abstraction drift
        payload = json.loads(resp.content.decode("utf-8"))

        self.assertIn("ok", payload)
        self.assertTrue(payload["ok"])
        self.assertIn("data", payload)

        data = payload["data"]

        # Required fields
        for key in [
            "application_id",
            "pet_id",
            "organization_id",
            "organization_contact_email",
            "email_status",
            "payload",
            "apply_url",
            "apply_hint",
            "applicant_message",
            "adoption",
            "journey",
            "created_at",
        ]:
            self.assertIn(key, data)

        # Sanity - ids match
        self.assertEqual(data["pet_id"], str(self.pet.pet_id))
        self.assertEqual(data["organization_id"], str(self.org.organization_id))

        # apply_url/hint should echo from pet
        self.assertEqual(data["apply_url"], self.pet.apply_url)
        self.assertEqual(data["apply_hint"], self.pet.apply_hint)
        self.assertEqual(data["applicant_message"], "I have experience with senior dogs.")
        self.assertEqual(data["adoption"]["fee"], "$195")
        self.assertEqual(data["adoption"]["requirements"], ["Requires a yard"])
        self.assertTrue(data["adoption"]["common_application_accepted"])
        self.assertEqual(data["organization_contact_email"], self.org.contact_email)
        self.assertEqual(data["journey"]["stage"], "COMPLETE_RESCUE_FORM")
        self.assertEqual(data["journey"]["tone"], "action_required")

    def test_apply_requires_application_ready_profile(self):
        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.post(
            f"/api/v1/pets/{self.pet.pet_id}/apply",
            data={"message": "I would love to adopt.", "payload": {}},
            format="json",
        )

        self.assertEqual(resp.status_code, 400)
        payload = json.loads(resp.content.decode("utf-8"))
        self.assertFalse(payload["ok"])
        self.assertIn("verification", payload["error"]["details"])

    def test_apply_respects_free_application_limit(self):
        self._mark_user_application_ready()
        client = APIClient()
        client.force_authenticate(user=self.user)

        for external_id in ["p2", "p3", "p4"]:
            pet = self._create_pet(external_id)
            Application.objects.create(
                user=self.user,
                pet=pet,
                organization=self.org,
                payload={},
                profile_snapshot={},
                handoff_payload={},
            )

        resp = client.post(
            f"/api/v1/pets/{self.pet.pet_id}/apply",
            data={"message": "I'd love to adopt.", "payload": {}},
            format="json",
        )

        self.assertEqual(resp.status_code, 400)
        payload = json.loads(resp.content.decode("utf-8"))
        self.assertFalse(payload["ok"])
        self.assertIn("applications", payload["error"]["details"])

    def test_apply_allows_existing_application_update_after_limit_is_reached(self):
        self._mark_user_application_ready()
        client = APIClient()
        client.force_authenticate(user=self.user)

        existing = Application.objects.create(
            user=self.user,
            pet=self.pet,
            organization=self.org,
            payload={"message": "Original note"},
            profile_snapshot={},
            handoff_payload={},
        )
        for external_id in ["p2", "p3"]:
            pet = self._create_pet(external_id)
            Application.objects.create(
                user=self.user,
                pet=pet,
                organization=self.org,
                payload={},
                profile_snapshot={},
                handoff_payload={},
            )

        resp = client.post(
            f"/api/v1/pets/{self.pet.pet_id}/apply",
            data={"message": "Updated note", "payload": {}},
            format="json",
        )

        self.assertEqual(resp.status_code, 200)
        payload = json.loads(resp.content.decode("utf-8"))
        self.assertTrue(payload["ok"])
        existing.refresh_from_db()
        self.assertEqual(existing.payload["message"], "Updated note")
