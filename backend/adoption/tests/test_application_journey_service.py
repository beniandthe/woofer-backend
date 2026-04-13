from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from adoption.models import Application, Organization, Pet
from adoption.services.application_journey_service import ApplicationJourneyService


User = get_user_model()


class ApplicationJourneyServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="journey-user", password="pass1234")
        self.org = Organization.objects.create(
            source="TEST",
            source_org_id="journey-org",
            name="Northwest Rescue",
            contact_email="adopt@northwest.test",
            location="Seattle, WA",
            is_active=True,
        )

    def _create_application(self, *, apply_url="", apply_hint="", email_status=Application.EmailStatus.SENT):
        pet = Pet.objects.create(
            source="TEST",
            external_id=f"pet-{apply_url or 'none'}-{email_status}-{Pet.objects.count()}",
            organization=self.org,
            name="Mabel",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now(),
            photos=[],
            ai_description="Gentle and steady.",
            temperament_tags=[],
            apply_url=apply_url,
            apply_hint=apply_hint,
        )
        return Application.objects.create(
            user=self.user,
            pet=pet,
            organization=self.org,
            payload={},
            handoff_payload={},
            email_status=email_status,
        )

    def test_build_returns_complete_rescue_form_when_apply_url_exists(self):
        application = self._create_application(
            apply_url="https://example.org/apply",
            apply_hint="Finish the rescue questionnaire.",
        )

        journey = ApplicationJourneyService.build(application)

        self.assertEqual(journey["stage"], "COMPLETE_RESCUE_FORM")
        self.assertEqual(journey["tone"], "action_required")
        self.assertEqual(journey["primary_action"]["href"], "https://example.org/apply")
        self.assertIn("Finish the rescue questionnaire.", journey["checklist"][0]["body"])

    def test_build_returns_waiting_stage_when_no_apply_url_exists(self):
        application = self._create_application(
            apply_url="",
            apply_hint="",
        )

        journey = ApplicationJourneyService.build(application)

        self.assertEqual(journey["stage"], "WAITING_ON_RESCUE")
        self.assertEqual(journey["tone"], "waiting")
        self.assertIsNone(journey["primary_action"])
        self.assertIn("on file", journey["summary"])

    def test_build_returns_follow_up_stage_when_notification_failed(self):
        application = self._create_application(
            apply_url="https://example.org/apply",
            email_status=Application.EmailStatus.FAILED,
        )

        journey = ApplicationJourneyService.build(application)

        self.assertEqual(journey["stage"], "FOLLOW_UP_DIRECTLY")
        self.assertEqual(journey["tone"], "follow_up")
        self.assertEqual(journey["primary_action"]["label"], "Open the rescue application")
        self.assertIn("contact the rescue directly", journey["summary"])
