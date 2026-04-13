import json
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient
from django.utils import timezone
from django.contrib.auth import get_user_model

from adoption.models import Organization, Pet, Application
from adoption.api.serializers.applications_list import ApplicationsListItemSerializer


User = get_user_model()


class ApplicationsListTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="u", password="pass1234")

        self.org = Organization.objects.create(
            source="TEST",
            source_org_id="O1",
            name="Test Org",
            contact_email="org@example.com",
            location="LA",
            adoption_process="Submit the form, then schedule a meet-and-greet.",
            adoption_url="https://example.org/adopt",
            meet_pets="Meet by appointment only.",
            is_common_application_accepted=True,
            is_active=True,
        )

        self.pet = Pet.objects.create(
            source="TEST",
            external_id="P1",
            organization=self.org,
            name="Pet 1",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now(),
            photos=[],
            ai_description="ai",
            temperament_tags=[],
            apply_url="https://example.org/apply",
            apply_hint="Apply via Test Org",
            adoption_fee="$250",
            adoption_requirements=["Good with kids", "Requires a yard"],
        )

        Application.objects.create(
            user=self.user,
            pet=self.pet,
            organization=self.org,
            payload={"message": "We are ready for a medium-energy dog."},
            handoff_payload={
                "version": "v1",
                "type": "APPLICATION_HANDOFF",
                "generated_at": timezone.now().isoformat(),
                "pet": {
                    "apply_url": "https://example.org/apply",
                },
                "disclaimer": {
                    "application_is_not_approval": True,
                },
            },
        )

    def test_list_returns_enveloped_items(self):
        client = APIClient()
        client.force_authenticate(user=self.user)

        resp = client.get("/api/v1/applications")
        self.assertEqual(resp.status_code, 200)

        payload = json.loads(resp.content.decode("utf-8"))
        self.assertTrue(payload["ok"])

        items = payload["data"]["items"]
        self.assertEqual(len(items), 1)

        item = items[0]
        self.assertEqual(item["pet_id"], str(self.pet.pet_id))

        # demo-grade fields
        self.assertIn("apply_url", item)
        self.assertIn("apply_hint", item)
        self.assertIn("organization_contact_email", item)
        self.assertEqual(item["organization_contact_email"], "org@example.com")
        self.assertEqual(item["apply_url"], "https://example.org/apply")
        self.assertEqual(item["apply_hint"], "Apply via Test Org")
        self.assertEqual(item["applicant_message"], "We are ready for a medium-energy dog.")
        self.assertEqual(item["adoption"]["fee"], "$250")
        self.assertEqual(item["adoption"]["requirements"], ["Good with kids", "Requires a yard"])

        self.assertIn("email_status", item)
        self.assertIn("created_at", item)

        # mini pet card
        self.assertEqual(item["pet_name"], "Pet 1")
        self.assertEqual(item["organization_name"], "Test Org")
        self.assertEqual(item["organization_location"], "LA")
        self.assertIn("pet", item)
        self.assertEqual(item["pet"]["pet_id"], str(self.pet.pet_id))
        self.assertEqual(item["pet"]["organization"]["organization_id"], str(self.org.organization_id))

        # handoff summary (whitelisted)
        self.assertIn("handoff", item)
        self.assertEqual(item["handoff"]["version"], "v1")
        self.assertEqual(item["handoff"]["type"], "APPLICATION_HANDOFF")
        self.assertTrue(item["handoff"]["disclaimer"]["application_is_not_approval"])
        self.assertTrue(item["handoff"]["apply_url_present"])
        self.assertIn("journey", item)
        self.assertEqual(item["journey"]["stage"], "COMPLETE_RESCUE_FORM")
        self.assertEqual(item["journey"]["tone"], "action_required")

    def test_applications_list_serializer_uses_selected_related_data(self):
        apps = list(Application.objects.for_user_list(self.user))

        with CaptureQueriesContext(connection) as captured:
            data = ApplicationsListItemSerializer(apps, many=True).data

        self.assertEqual(len(data), 1)
        self.assertIn("display", data[0]["pet"])
        self.assertEqual(len(captured), 0)
