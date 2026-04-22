import json
from django.test import TestCase
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient
from accounts.models import User
from adoption.models import (
    Organization,
    Pet,
    AdopterProfile,
    AdopterVerificationAsset,
    Application,
    ApplicationMessage,
    ApplicationPaymentRequest,
)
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

    def _mark_user_application_ready(self, *, verified=False):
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
        if verified:
            profile.id_verification_status = AdopterProfile.VerificationStatus.VERIFIED
        profile.save(
            update_fields=[
                "phone_number",
                "address_line_1",
                "city",
                "state_region",
                "home_postal_code",
                "housing_status",
                "work_schedule",
                "id_verification_status",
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

    def test_create_application_is_enveloped_and_idempotent(self):
        self._mark_user_application_ready()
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
        self._mark_user_application_ready()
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

    def test_application_rejects_user_without_application_ready_profile(self):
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
        self._mark_user_application_ready()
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

    def test_application_detail_includes_thread_messages(self):
        self._mark_user_application_ready()
        client = APIClient()
        client.force_authenticate(user=self.user)
        create = client.post(
            f"/api/v1/pets/{self.pet.pet_id}/apply",
            {"payload": {"message": "I have a calm home and can visit this week."}},
            format="json",
        )
        self.assertEqual(create.status_code, 200)
        application_id = json.loads(create.content.decode("utf-8"))["data"]["application_id"]

        detail = client.get(f"/api/v1/applications/{application_id}")

        self.assertEqual(detail.status_code, 200)
        payload = json.loads(detail.content.decode("utf-8"))
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["application_id"], application_id)
        self.assertEqual(len(payload["data"]["messages"]), 1)
        self.assertEqual(payload["data"]["messages"][0]["sender_type"], "SYSTEM")

    def test_org_portal_can_post_message_and_payment_request(self):
        self._mark_user_application_ready()
        self.org1.stripe_connected_account_id = "acct_connected_ready"
        self.org1.stripe_connect_status = Organization.ConnectStatus.READY
        self.org1.stripe_connect_transfers_enabled = True
        self.org1.stripe_connect_payouts_enabled = True
        self.org1.save(
            update_fields=[
                "stripe_connected_account_id",
                "stripe_connect_status",
                "stripe_connect_transfers_enabled",
                "stripe_connect_payouts_enabled",
                "updated_at",
            ]
        )
        client = APIClient()
        client.force_authenticate(user=self.user)
        create = client.post(
            f"/api/v1/pets/{self.pet.pet_id}/apply",
            {"payload": {"message": "Happy to answer any questions."}},
            format="json",
        )
        self.assertEqual(create.status_code, 200)
        application_id = json.loads(create.content.decode("utf-8"))["data"]["application_id"]
        application = Application.objects.get(application_id=application_id)

        org_message = self.client.post(
            f"/api/v1/applications/{application.application_id}/org/{application.organization_access_token}/messages",
            {"body": "Thanks for applying. We would love to schedule a meet-and-greet."},
            format="json",
        )
        self.assertEqual(org_message.status_code, 200)

        org_review = self.client.post(
            f"/api/v1/applications/{application.application_id}/org/{application.organization_access_token}/review",
            {"status": "UNDER_REVIEW"},
            format="json",
        )
        self.assertEqual(org_review.status_code, 200)

        org_payment = self.client.post(
            f"/api/v1/applications/{application.application_id}/org/{application.organization_access_token}/payment-requests",
            {
                "title": "Adoption payment",
                "instructions": "This covers the adoption fee once you're ready to finalize.",
                "adoption_fee_cents": 25000,
                "currency": "usd",
            },
            format="json",
        )
        self.assertEqual(org_payment.status_code, 200)

        application.refresh_from_db()
        self.assertEqual(
            application.organization_review_status,
            Application.OrganizationReviewStatus.UNDER_REVIEW,
        )
        self.assertTrue(
            ApplicationMessage.objects.filter(
                application=application,
                sender_type=ApplicationMessage.SenderType.ORGANIZATION,
            ).exists()
        )
        payment_request = ApplicationPaymentRequest.objects.get(application=application)
        self.assertEqual(payment_request.adoption_fee_cents, 25000)
        self.assertEqual(payment_request.woofer_fee_cents, 1250)
        self.assertEqual(payment_request.total_cents, 26250)
