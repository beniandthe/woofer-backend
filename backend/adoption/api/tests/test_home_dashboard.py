import json

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from django.contrib.auth import get_user_model
from adoption.models import AdopterProfile, Application, Interest, Organization, Pet


User = get_user_model()


class HomeDashboardTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="dashboard-user", password="pass1234")
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.org = Organization.objects.create(
            source="TEST",
            source_org_id="dashboard-org",
            name="Paws Rescue",
            contact_email="adopt@example.org",
            location="Los Angeles, CA",
            is_active=True,
        )

    def test_home_dashboard_returns_new_matches_alerts_and_updates_last_visit(self):
        previous_visit = timezone.now() - timezone.timedelta(days=2)
        profile, _ = AdopterProfile.objects.get_or_create(user=self.user)
        profile.last_home_visit_at = previous_visit
        profile.save(update_fields=["last_home_visit_at"])

        new_pet = Pet.objects.create(
            source="TEST",
            external_id="dashboard-new",
            organization=self.org,
            name="Nova",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now() - timezone.timedelta(hours=1),
            photos=[],
            ai_description="Fresh arrival.",
            temperament_tags=[],
        )
        Pet.objects.create(
            source="TEST",
            external_id="dashboard-old",
            organization=self.org,
            name="Older Pet",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=previous_visit - timezone.timedelta(days=1),
            photos=[],
            ai_description="Older listing.",
            temperament_tags=[],
        )

        shortlist_pet = Pet.objects.create(
            source="TEST",
            external_id="dashboard-shortlist",
            organization=self.org,
            name="Maple",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now() - timezone.timedelta(days=3),
            photos=[],
            ai_description="Saved for later.",
            temperament_tags=[],
        )
        Interest.objects.create(
            user=self.user,
            pet=shortlist_pet,
            notification_status=Interest.NotificationStatus.SENT,
        )

        applied_pet = Pet.objects.create(
            source="TEST",
            external_id="dashboard-application",
            organization=self.org,
            name="Juniper",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now() - timezone.timedelta(days=1),
            photos=[],
            ai_description="Needs your application follow-up.",
            temperament_tags=[],
            apply_url="https://example.org/apply",
            apply_hint="Complete the rescue questionnaire.",
        )
        Application.objects.create(
            user=self.user,
            pet=applied_pet,
            organization=self.org,
            payload={},
            handoff_payload={},
        )

        resp = self.client.get("/api/v1/dashboard/home")
        self.assertEqual(resp.status_code, 200)

        payload = json.loads(resp.content.decode("utf-8"))
        self.assertTrue(payload["ok"])
        data = payload["data"]

        self.assertEqual(data["new_match_count"], 1)
        self.assertEqual(data["new_matches"][0]["pet_id"], str(new_pet.pet_id))
        self.assertEqual(data["shortlist_count"], 1)
        self.assertEqual(data["application_summary"]["action_required_count"], 1)
        self.assertEqual(data["alerts"][0]["kind"], "application")
        self.assertIn("new_matches", [alert["kind"] for alert in data["alerts"]])
        self.assertIn("likes", [alert["kind"] for alert in data["alerts"]])

        profile.refresh_from_db()
        self.assertIsNotNone(profile.last_home_visit_at)
        self.assertGreater(profile.last_home_visit_at, previous_visit)
