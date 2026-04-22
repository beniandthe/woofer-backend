import json
from django.test import TestCase
from django.utils import timezone
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from django.contrib.auth import get_user_model
from adoption.models import Organization, Pet, Application, AdopterProfile, AdopterVerificationAsset

User = get_user_model()


class ApplicationHandoffTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="u", password="pass1234")
        self.user.first_name = "Amy"
        self.user.last_name = "Rivera"
        self.user.email = "amy@example.com"
        self.user.save(update_fields=["first_name", "last_name", "email"])
        self.org = Organization.objects.create(
            source="TEST",
            source_org_id="org1",
            name="Test Org",
            contact_email="o@example.com",
            location="LA",
            postal_code="90012",
            adoption_process="Complete the form and schedule a meet-and-greet.",
            adoption_url="https://example.org/adopt",
            meet_pets="Meet pets by appointment.",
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
            ai_description="ai",
            temperament_tags=[],
            apply_url="https://example.org/apply",
            apply_hint="Fill out the form",
            adoption_fee="$225",
            adoption_requirements=["Requires a yard", "Good with kids"],
        )
        # ensure profile exists with prefs
        profile, _ = AdopterProfile.objects.get_or_create(user=self.user)
        profile.preferences = {"max_distance_miles": 50}
        profile.id_verification_status = AdopterProfile.VerificationStatus.VERIFIED
        profile.id_verification_verified_at = timezone.now()
        profile.display_name = "Amy + Otis"
        profile.profile_headline = "A calm home for overlooked pets."
        profile.bio = "Remote worker with a soft spot for shy dogs."
        profile.hometown_label = "Los Angeles, CA"
        profile.phone_number = "206-555-0102"
        profile.address_line_1 = "123 Main St"
        profile.city = "Los Angeles"
        profile.state_region = "CA"
        profile.housing_status = AdopterProfile.HousingStatus.OWN
        profile.has_fenced_yard = True
        profile.primary_caregiver_name = "Amy"
        profile.secondary_caregiver_name = "Jordan"
        profile.past_pets_summary = "Raised with rescue dogs."
        profile.work_schedule = AdopterProfile.WorkSchedule.REMOTE
        if hasattr(profile, "home_postal_code"):
            profile.home_postal_code = "90012"
        profile.save()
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

    def test_application_persists_profile_snapshot_and_handoff(self):
        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.post(
            f"/api/v1/pets/{self.pet.pet_id}/apply",
            data={"message": "We have a fenced yard and flexible timing.", "payload": {}},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)

        payload = json.loads(resp.content.decode("utf-8"))
        self.assertTrue(payload["ok"])
        app_id = payload["data"]["application_id"]

        app = Application.objects.get(application_id=app_id)
        self.assertIn("preferences", app.profile_snapshot)
        self.assertEqual(app.profile_snapshot["preferences"].get("max_distance_miles"), 50)

        self.assertEqual(app.handoff_payload.get("version"), "v1")
        self.assertEqual(app.handoff_payload["pet"]["pet_id"], str(self.pet.pet_id))
        self.assertEqual(app.handoff_payload["organization"]["organization_id"], str(self.org.organization_id))
        self.assertEqual(app.handoff_payload["adopter"]["message"], "We have a fenced yard and flexible timing.")
        self.assertTrue(app.handoff_payload["adopter"]["verification"]["can_apply"])
        self.assertIsInstance(
            app.handoff_payload["adopter"]["verification"]["id_verification_verified_at"],
            str,
        )
        self.assertEqual(app.handoff_payload["adopter"]["profile_snapshot"]["address_line_1"], "123 Main St")
        self.assertEqual(app.handoff_payload["adopter"]["profile_snapshot"]["display_name"], "Amy + Otis")
        self.assertTrue(app.handoff_payload["adopter"]["profile_snapshot"]["has_fenced_yard"])
        self.assertEqual(app.handoff_payload["adopter"]["profile_snapshot"]["primary_caregiver_name"], "Amy")
        self.assertEqual(app.handoff_payload["application"]["message"], "We have a fenced yard and flexible timing.")
        self.assertEqual(app.handoff_payload["pet"]["adoption"]["fee"], "$225")
        self.assertTrue(app.handoff_payload["pet"]["adoption"]["common_application_accepted"])
        self.assertTrue(app.handoff_payload["disclaimer"]["application_is_not_approval"])

    def test_application_is_idempotent_same_application(self):
        client = APIClient()
        client.force_authenticate(user=self.user)

        r1 = client.post(f"/api/v1/pets/{self.pet.pet_id}/apply", data={"payload": {}}, format="json")
        r2 = client.post(f"/api/v1/pets/{self.pet.pet_id}/apply", data={"payload": {}}, format="json")

        p1 = json.loads(r1.content.decode("utf-8"))
        p2 = json.loads(r2.content.decode("utf-8"))
        self.assertEqual(p1["data"]["application_id"], p2["data"]["application_id"])

    def test_repeat_apply_updates_stored_message_without_creating_new_record(self):
        client = APIClient()
        client.force_authenticate(user=self.user)

        first = client.post(
            f"/api/v1/pets/{self.pet.pet_id}/apply",
            data={"message": "We have a calm home.", "payload": {}},
            format="json",
        )
        second = client.post(
            f"/api/v1/pets/{self.pet.pet_id}/apply",
            data={"message": "We have a calm home and a fenced yard.", "payload": {}},
            format="json",
        )

        p1 = json.loads(first.content.decode("utf-8"))
        p2 = json.loads(second.content.decode("utf-8"))
        self.assertEqual(p1["data"]["application_id"], p2["data"]["application_id"])

        app = Application.objects.get(application_id=p1["data"]["application_id"])
        self.assertEqual(app.payload["message"], "We have a calm home and a fenced yard.")
