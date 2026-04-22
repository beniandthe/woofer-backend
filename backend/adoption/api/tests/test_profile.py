import json
from django.db import connection
from django.test import TestCase
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.utils import CaptureQueriesContext
from unittest.mock import patch
from rest_framework.test import APIClient

from django.contrib.auth import get_user_model
from adoption.api.serializers.profile import AdopterProfileSerializer
from adoption.models import AdopterProfile, AdopterVerificationAsset, Application, Organization, Pet, WooferPayment
from django.utils import timezone


User = get_user_model()

def parse(resp):
    return json.loads(resp.content.decode("utf-8"))

class ProfileEndpointTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="u", password="pass1234")
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def _mark_application_ready(self):
        profile = AdopterProfile.objects.get_or_create(user=self.user)[0]
        self.user.first_name = "Amy"
        self.user.last_name = "Rivera"
        self.user.email = "amy@example.com"
        self.user.username = "amy@example.com"
        self.user.save()
        profile.phone_number = "206-555-0102"
        profile.address_line_1 = "123 Main St"
        profile.city = "Seattle"
        profile.state_region = "WA"
        profile.home_postal_code = "98101"
        profile.housing_status = "OWN"
        profile.work_schedule = "REMOTE"
        profile.save()

        residence = SimpleUploadedFile("lease.pdf", b"lease", content_type="application/pdf")
        home_photo = SimpleUploadedFile("living-room.jpg", b"jpg", content_type="image/jpeg")
        self.client.post(
            "/api/v1/profile/verification-assets",
            {"kind": "RESIDENCE_PROOF", "file": residence},
            format="multipart",
        )
        self.client.post(
            "/api/v1/profile/verification-assets",
            {"kind": "HOME_PHOTO", "file": home_photo},
            format="multipart",
        )
        return profile

    def test_profile_get_creates_default_profile(self):
        resp = self.client.get("/api/v1/profile")
        self.assertEqual(resp.status_code, 200)

        payload = parse(resp)
        self.assertTrue(payload["ok"])

        data = payload["data"]
        self.assertEqual(data["user_id"], str(self.user.id))

        # Default-based optional fields 
        self.assertEqual(data["home_type"], "OTHER")
        self.assertEqual(data["housing_status"], "OTHER")
        self.assertEqual(data["activity_level"], "MED")
        self.assertEqual(data["experience_level"], "SOME")
        self.assertEqual(data["work_schedule"], "OTHER")

        self.assertFalse(data["has_kids"])
        self.assertFalse(data["has_dogs"])
        self.assertFalse(data["has_cats"])
        self.assertEqual(data["display_name"], "")
        self.assertEqual(data["profile_headline"], "")
        self.assertEqual(data["bio"], "")
        self.assertEqual(data["hometown_label"], "")
        self.assertFalse(data["has_fenced_yard"])
        self.assertEqual(data["past_pets_summary"], "")
        self.assertEqual(data["primary_caregiver_name"], "")
        self.assertEqual(data["secondary_caregiver_name"], "")
        self.assertEqual(data["phone_number"], "")
        self.assertEqual(data["address_line_1"], "")
        self.assertEqual(data["city"], "")
        self.assertTrue(data["notify_new_matches"])
        self.assertTrue(data["notify_application_updates"])
        self.assertEqual(data["default_feed_mode"], "best_match")
        self.assertTrue(data["play_landing_intro"])
        self.assertFalse(data["reduced_motion"])
        self.assertEqual(data["id_verification_status"], "NOT_STARTED")
        self.assertEqual(data["id_verification_provider"], "")
        self.assertIsNone(data["id_verification_verified_at"])
        self.assertIsNone(data["id_verification_last_checked_at"])
        self.assertEqual(data["id_verification_last_error"], "")
        self.assertEqual(data["housing_verification_status"], "NOT_STARTED")
        self.assertEqual(data["verification_access_status"], "NOT_REQUESTED")
        self.assertEqual(data["verification_payment_status"], "NONE")
        self.assertIsNone(data["verification_payment_paid_at"])
        self.assertIsNone(data["verification_beta_requested_at"])
        self.assertEqual(data["verification_assets"]["counts"]["id_document"], 0)
        self.assertEqual(data["verification_assets"]["counts"]["residence_proof"], 0)
        self.assertEqual(data["verification_assets"]["counts"]["home_photos"], 0)
        self.assertFalse(data["application_ready"])
        self.assertEqual(data["application_quota"]["tier_code"], "application_ready")
        self.assertEqual(data["application_quota"]["limit"], 3)
        self.assertEqual(data["application_quota"]["used"], 0)
        self.assertEqual(data["application_quota"]["remaining"], 3)
        self.assertFalse(data["can_apply"])

        self.assertEqual(data["preferences"], {})

    def test_profile_put_partial_update_updates_only_provided_fields(self):
        self.client.get("/api/v1/profile")

        body = {
            "display_name": "Amy + Otis",
            "profile_headline": "A calm Los Angeles home for overlooked pets.",
            "bio": "Remote worker with a soft spot for shy dogs.",
            "hometown_label": "Los Angeles, CA",
            "home_type": "APARTMENT",
            "housing_status": "RENT",
            "has_cats": True,
            "has_fenced_yard": True,
            "past_pets_summary": "Raised with rescue dogs.",
            "primary_caregiver_name": "Amy",
            "secondary_caregiver_name": "Jordan",
            "phone_number": "206-555-0102",
            "address_line_1": "123 Main St",
            "city": "Seattle",
            "state_region": "WA",
            "work_schedule": "HYBRID",
            "notify_woofer_tips": True,
            "default_feed_mode": "nearby",
            "reduced_motion": True,
            "preferences": {"max_distance_miles": 25},
        }
        resp = self.client.put("/api/v1/profile", body, format="json")
        self.assertEqual(resp.status_code, 200)

        payload = parse(resp)
        self.assertTrue(payload["ok"])

        data = payload["data"]
        self.assertEqual(data["display_name"], "Amy + Otis")
        self.assertEqual(data["profile_headline"], "A calm Los Angeles home for overlooked pets.")
        self.assertEqual(data["bio"], "Remote worker with a soft spot for shy dogs.")
        self.assertEqual(data["hometown_label"], "Los Angeles, CA")
        self.assertEqual(data["home_type"], "APARTMENT")
        self.assertEqual(data["housing_status"], "RENT")
        self.assertTrue(data["has_cats"])
        self.assertTrue(data["has_fenced_yard"])
        self.assertEqual(data["past_pets_summary"], "Raised with rescue dogs.")
        self.assertEqual(data["primary_caregiver_name"], "Amy")
        self.assertEqual(data["secondary_caregiver_name"], "Jordan")
        self.assertEqual(data["phone_number"], "206-555-0102")
        self.assertEqual(data["address_line_1"], "123 Main St")
        self.assertEqual(data["city"], "Seattle")
        self.assertEqual(data["state_region"], "WA")
        self.assertEqual(data["work_schedule"], "HYBRID")
        self.assertTrue(data["notify_woofer_tips"])
        self.assertEqual(data["default_feed_mode"], "nearby")
        self.assertTrue(data["reduced_motion"])
        self.assertEqual(data["preferences"]["max_distance_miles"], 25)

        # Unspecified fields should remain defaults
        self.assertEqual(data["activity_level"], "MED")
        self.assertEqual(data["experience_level"], "SOME")
        self.assertFalse(data["has_kids"])
        self.assertFalse(data["has_dogs"])

    def test_profile_put_rejects_invalid_choice_values(self):
        self.client.get("/api/v1/profile")

        resp = self.client.put("/api/v1/profile", {"home_type": "CASTLE"}, format="json")
        self.assertEqual(resp.status_code, 400)

        payload = parse(resp)
        self.assertFalse(payload["ok"])
        self.assertIn("error", payload)

    def test_profile_put_ignores_unknown_fields(self):
        self.client.get("/api/v1/profile")

        resp = self.client.put(
            "/api/v1/profile",
            {"unknown_field": "x", "preferences": {"max_distance_miles": 10}},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)

        payload = parse(resp)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["preferences"]["max_distance_miles"], 10)
        self.assertNotIn("unknown_field", payload["data"])

    def test_profile_put_normalizes_structured_preferences(self):
        self.client.get("/api/v1/profile")

        resp = self.client.put(
            "/api/v1/profile",
            {
                "preferences": {
                    "preferred_species": ["cat", "DOG", "dog"],
                    "preferred_sizes": ["L", "S", "L"],
                    "preferred_age_groups": ["adult", "young"],
                    "max_distance_miles": "35",
                    "open_to_foster": True,
                    "unknown_pref": "ignored",
                },
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 200)

        payload = parse(resp)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["preferences"]["preferred_species"], ["DOG", "CAT"])
        self.assertEqual(payload["data"]["preferences"]["preferred_sizes"], ["S", "L"])
        self.assertEqual(payload["data"]["preferences"]["preferred_age_groups"], ["YOUNG", "ADULT"])
        self.assertEqual(payload["data"]["preferences"]["max_distance_miles"], 35)
        self.assertTrue(payload["data"]["preferences"]["open_to_foster"])
        self.assertNotIn("unknown_pref", payload["data"]["preferences"])

    def test_profile_put_rejects_invalid_preferences(self):
        self.client.get("/api/v1/profile")

        resp = self.client.put(
            "/api/v1/profile",
            {
                "preferences": {
                    "preferred_species": ["RABBIT"],
                    "max_distance_miles": 5001,
                },
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

        payload = parse(resp)
        self.assertFalse(payload["ok"])
        error_details = payload["error"]["details"]
        self.assertIn("preferred_species", error_details["preferences"])
        self.assertIn("max_distance_miles", error_details["preferences"])

    def test_profile_get_unlocks_apply_when_application_ready_is_complete(self):
        self._mark_application_ready()

        resp = self.client.get("/api/v1/profile")

        self.assertEqual(resp.status_code, 200)
        payload = parse(resp)
        self.assertTrue(payload["ok"])
        self.assertTrue(payload["data"]["application_ready"])
        self.assertTrue(payload["data"]["can_apply"])
        self.assertEqual(payload["data"]["application_quota"]["remaining"], 3)

    def test_profile_get_shows_limit_reached_when_free_window_is_full(self):
        profile = self._mark_application_ready()
        org = Organization.objects.create(
            source="TEST",
            source_org_id="org-limit",
            name="Limit Org",
            contact_email="limit@example.com",
            location="Seattle, WA",
            is_active=True,
        )
        for idx in range(3):
            pet = Pet.objects.create(
                source="TEST",
                external_id=f"limit-{idx}",
                organization=org,
                name=f"Limit Pet {idx}",
                species=Pet.Species.DOG,
                status=Pet.Status.ACTIVE,
                listed_at=timezone.now(),
                photos=[],
                raw_description="raw",
                ai_description="ai",
                temperament_tags=[],
            )
            Application.objects.create(
                user=self.user,
                pet=pet,
                organization=org,
                payload={},
                profile_snapshot={},
                handoff_payload={},
            )

        resp = self.client.get("/api/v1/profile")

        self.assertEqual(resp.status_code, 200)
        payload = parse(resp)
        self.assertTrue(payload["ok"])
        self.assertTrue(payload["data"]["application_ready"])
        self.assertFalse(payload["data"]["can_apply"])
        self.assertEqual(payload["data"]["application_quota"]["limit"], 3)
        self.assertEqual(payload["data"]["application_quota"]["used"], 3)
        self.assertEqual(payload["data"]["application_quota"]["remaining"], 0)

    def test_profile_get_raises_limit_for_verified_users(self):
        profile = self._mark_application_ready()
        profile.id_verification_status = AdopterProfile.VerificationStatus.VERIFIED
        profile.save(update_fields=["id_verification_status", "updated_at"])

        resp = self.client.get("/api/v1/profile")

        self.assertEqual(resp.status_code, 200)
        payload = parse(resp)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["application_quota"]["tier_code"], "woofer_verified")
        self.assertEqual(payload["data"]["application_quota"]["limit"], 10)
        self.assertEqual(payload["data"]["application_quota"]["remaining"], 10)

    def test_profile_serializer_uses_user_id_without_extra_query(self):
        profile = AdopterProfile.objects.get_or_create(user=self.user)[0]

        with CaptureQueriesContext(connection) as captured:
            data = AdopterProfileSerializer(profile).data

        self.assertEqual(data["user_id"], str(self.user.id))
        self.assertLessEqual(len(captured), 3)

    def test_identity_verification_submit_sets_in_review_when_ready(self):
        profile = AdopterProfile.objects.get_or_create(user=self.user)[0]
        self.user.first_name = "Amy"
        self.user.last_name = "Rivera"
        self.user.email = "amy@example.com"
        self.user.username = "amy@example.com"
        self.user.save()
        profile.phone_number = "206-555-0102"
        profile.save()

        upload = SimpleUploadedFile("id.png", b"id-image", content_type="image/png")
        upload_resp = self.client.post(
            "/api/v1/profile/verification-assets",
            {"kind": "ID_DOCUMENT", "file": upload},
            format="multipart",
        )
        self.assertEqual(upload_resp.status_code, 200)

        resp = self.client.post("/api/v1/profile/verification/id-submit", {}, format="json")
        self.assertEqual(resp.status_code, 200)

        payload = parse(resp)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["id_verification_status"], "IN_REVIEW")

        profile.refresh_from_db()
        self.assertEqual(profile.id_verification_status, "IN_REVIEW")

    @patch("adoption.api.views.profile_verification.StripeIdentityService.create_identity_verification_session")
    def test_identity_verification_start_returns_stripe_session(self, mock_start):
        mock_start.return_value = {
            "verification_session_id": "vs_test_123",
            "verification_url": "https://verify.stripe.com/session/test",
            "status": "requires_input",
        }

        resp = self.client.post(
            "/api/v1/profile/verification/id/start",
            {"return_url": "http://127.0.0.1:8001/account/verification/?identity=return"},
            format="json",
        )

        self.assertEqual(resp.status_code, 200)
        payload = parse(resp)
        self.assertTrue(payload["ok"])
        self.assertEqual(
            payload["data"]["verification_url"],
            "https://verify.stripe.com/session/test",
        )
        mock_start.assert_called_once_with(
            user=self.user,
            return_url="http://127.0.0.1:8001/account/verification/?identity=return",
        )

    @patch("adoption.api.views.profile_verification.StripeIdentityService.confirm_identity_verification")
    def test_identity_verification_confirm_updates_profile(self, mock_confirm):
        profile = AdopterProfile.objects.get_or_create(user=self.user)[0]
        profile.id_verification_status = "VERIFIED"
        profile.id_verification_provider = "STRIPE_IDENTITY"
        profile.save(
            update_fields=["id_verification_status", "id_verification_provider", "updated_at"]
        )
        mock_confirm.return_value = profile

        resp = self.client.post(
            "/api/v1/profile/verification/id/confirm",
            {"session_id": "vs_test_123"},
            format="json",
        )

        self.assertEqual(resp.status_code, 200)
        payload = parse(resp)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["id_verification_status"], "VERIFIED")
        self.assertEqual(payload["data"]["id_verification_provider"], "STRIPE_IDENTITY")
        mock_confirm.assert_called_once_with(user=self.user, session_id="vs_test_123")

    def test_identity_verification_submit_rejects_incomplete_profile(self):
        resp = self.client.post("/api/v1/profile/verification/id-submit", {}, format="json")
        self.assertEqual(resp.status_code, 400)

        payload = parse(resp)
        self.assertFalse(payload["ok"])
        self.assertIn("verification", payload["error"]["details"])

    def test_profile_get_includes_paid_packet_timestamp(self):
        profile = AdopterProfile.objects.get_or_create(user=self.user)[0]
        paid_at = timezone.now()
        profile.verification_payment_status = AdopterProfile.VerificationPaymentStatus.PAID
        profile.save(update_fields=["verification_payment_status", "updated_at"])
        WooferPayment.objects.create(
            profile=profile,
            kind=WooferPayment.Kind.FULL_VERIFICATION,
            status=WooferPayment.Status.PAID,
            amount_cents=1200,
            currency="usd",
            paid_at=paid_at,
        )

        resp = self.client.get("/api/v1/profile")

        self.assertEqual(resp.status_code, 200)
        payload = parse(resp)
        self.assertEqual(payload["data"]["verification_payment_paid_at"], paid_at.isoformat().replace("+00:00", "Z"))

    def test_full_verification_submit_requires_profile_and_uploads(self):
        profile = AdopterProfile.objects.get_or_create(user=self.user)[0]
        self.user.first_name = "Amy"
        self.user.last_name = "Rivera"
        self.user.email = "amy@example.com"
        self.user.username = "amy@example.com"
        self.user.save()
        profile.phone_number = "206-555-0102"
        profile.address_line_1 = "123 Main St"
        profile.city = "Seattle"
        profile.state_region = "WA"
        profile.home_postal_code = "98101"
        profile.housing_status = "OWN"
        profile.work_schedule = "REMOTE"
        profile.verification_payment_status = "PAID"
        profile.save()

        residence = SimpleUploadedFile("lease.pdf", b"lease", content_type="application/pdf")
        home_photo = SimpleUploadedFile("living-room.jpg", b"jpg", content_type="image/jpeg")
        self.client.post(
            "/api/v1/profile/verification-assets",
            {"kind": "RESIDENCE_PROOF", "file": residence},
            format="multipart",
        )
        self.client.post(
            "/api/v1/profile/verification-assets",
            {"kind": "HOME_PHOTO", "file": home_photo},
            format="multipart",
        )

        resp = self.client.post("/api/v1/profile/verification/full-submit", {}, format="json")
        self.assertEqual(resp.status_code, 200)
        payload = parse(resp)
        self.assertEqual(payload["data"]["housing_verification_status"], "IN_REVIEW")

    def test_full_verification_submit_requires_payment_unlock(self):
        profile = AdopterProfile.objects.get_or_create(user=self.user)[0]
        self.user.first_name = "Amy"
        self.user.last_name = "Rivera"
        self.user.email = "amy@example.com"
        self.user.username = "amy@example.com"
        self.user.save()
        profile.phone_number = "206-555-0102"
        profile.address_line_1 = "123 Main St"
        profile.city = "Seattle"
        profile.state_region = "WA"
        profile.home_postal_code = "98101"
        profile.housing_status = "OWN"
        profile.work_schedule = "REMOTE"
        profile.save()

        residence = SimpleUploadedFile("lease.pdf", b"lease", content_type="application/pdf")
        home_photo = SimpleUploadedFile("living-room.jpg", b"jpg", content_type="image/jpeg")
        self.client.post(
            "/api/v1/profile/verification-assets",
            {"kind": "RESIDENCE_PROOF", "file": residence},
            format="multipart",
        )
        self.client.post(
            "/api/v1/profile/verification-assets",
            {"kind": "HOME_PHOTO", "file": home_photo},
            format="multipart",
        )

        resp = self.client.post("/api/v1/profile/verification/full-submit", {}, format="json")
        self.assertEqual(resp.status_code, 400)
        payload = parse(resp)
        self.assertFalse(payload["ok"])
        self.assertIn("verification", payload["error"]["details"])

    def test_home_photo_upload_rejects_non_image_file(self):
        upload = SimpleUploadedFile("not-image.pdf", b"pdf", content_type="application/pdf")
        resp = self.client.post(
            "/api/v1/profile/verification-assets",
            {"kind": "HOME_PHOTO", "file": upload},
            format="multipart",
        )
        self.assertEqual(resp.status_code, 400)
        payload = parse(resp)
        self.assertIn("file", payload["error"]["details"])

    def test_verification_asset_delete_removes_file_and_resets_status(self):
        profile = AdopterProfile.objects.get_or_create(user=self.user)[0]
        profile.id_verification_status = "IN_REVIEW"
        profile.save(update_fields=["id_verification_status"])

        upload = SimpleUploadedFile("id.png", b"id-image", content_type="image/png")
        upload_resp = self.client.post(
            "/api/v1/profile/verification-assets",
            {"kind": "ID_DOCUMENT", "file": upload},
            format="multipart",
        )
        self.assertEqual(upload_resp.status_code, 200)

        asset = AdopterVerificationAsset.objects.get(profile=profile, kind="ID_DOCUMENT")
        resp = self.client.delete(f"/api/v1/profile/verification-assets/{asset.asset_id}")

        self.assertEqual(resp.status_code, 200)
        payload = parse(resp)
        self.assertTrue(payload["ok"])
        self.assertIsNone(payload["data"]["verification_assets"]["id_document"])
        self.assertEqual(payload["data"]["id_verification_status"], "NOT_STARTED")
        self.assertFalse(
            AdopterVerificationAsset.objects.filter(asset_id=asset.asset_id).exists()
        )

