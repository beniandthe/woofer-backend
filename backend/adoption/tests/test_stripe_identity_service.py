from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.exceptions import ValidationError

from adoption.models import AdopterProfile
from adoption.services.stripe_identity_service import StripeIdentityService


User = get_user_model()


class StripeIdentityServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="amy@example.com",
            email="amy@example.com",
            password="pass1234",
            first_name="Amy",
            last_name="Rivera",
        )
        self.profile = AdopterProfile.objects.get_or_create(user=self.user)[0]
        self.profile.verification_payment_status = AdopterProfile.VerificationPaymentStatus.PAID
        self.profile.save(update_fields=["verification_payment_status", "updated_at"])

    @patch("adoption.services.stripe_identity_service.StripeIdentityService._stripe_client")
    def test_create_identity_verification_session_persists_session_reference(self, mock_client):
        create_stub = SimpleNamespace(
            id="vs_test_123",
            url="https://verify.stripe.com/session/test",
            status="requires_input",
        )
        mock_client.return_value = SimpleNamespace(
            v1=SimpleNamespace(
                identity=SimpleNamespace(
                    verification_sessions=SimpleNamespace(create=lambda params=None, options=None: create_stub)
                )
            )
        )

        result = StripeIdentityService.create_identity_verification_session(
            user=self.user,
            return_url="https://example.com/account/verification/?identity=return",
        )

        self.assertEqual(result["verification_session_id"], "vs_test_123")
        self.assertEqual(result["verification_url"], "https://verify.stripe.com/session/test")
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.stripe_identity_verification_session_id, "vs_test_123")
        self.assertEqual(self.profile.id_verification_provider, "STRIPE_IDENTITY")

    def test_create_identity_verification_session_requires_payment_unlock(self):
        self.profile.verification_payment_status = AdopterProfile.VerificationPaymentStatus.NONE
        self.profile.save(update_fields=["verification_payment_status", "updated_at"])

        with self.assertRaisesMessage(ValidationError, "Unlock Woofer Verified before starting Stripe Identity."):
            StripeIdentityService.create_identity_verification_session(
                user=self.user,
                return_url="https://example.com/account/verification/?identity=return",
            )

    @patch("adoption.services.stripe_identity_service.StripeIdentityService._stripe_client")
    def test_confirm_identity_verification_marks_profile_verified(self, mock_client):
        self.profile.stripe_identity_verification_session_id = "vs_test_123"
        self.profile.save(update_fields=["stripe_identity_verification_session_id", "updated_at"])
        retrieve_stub = SimpleNamespace(
            id="vs_test_123",
            status="verified",
            last_verification_report="vr_test_123",
            last_error=None,
        )
        mock_client.return_value = SimpleNamespace(
            v1=SimpleNamespace(
                identity=SimpleNamespace(
                    verification_sessions=SimpleNamespace(
                        retrieve=lambda session_id, params=None, options=None: retrieve_stub
                    )
                )
            )
        )

        profile = StripeIdentityService.confirm_identity_verification(user=self.user)

        self.assertEqual(profile.id_verification_status, AdopterProfile.VerificationStatus.VERIFIED)
        self.assertEqual(profile.id_verification_provider, "STRIPE_IDENTITY")
        self.assertEqual(profile.stripe_identity_last_verification_report_id, "vr_test_123")
        self.assertTrue(profile.id_verification_verified_at)

    @patch("adoption.services.stripe_identity_service.StripeIdentityService._stripe_client")
    def test_confirm_identity_verification_captures_retry_message(self, mock_client):
        self.profile.stripe_identity_verification_session_id = "vs_test_retry"
        self.profile.save(update_fields=["stripe_identity_verification_session_id", "updated_at"])
        retrieve_stub = SimpleNamespace(
            id="vs_test_retry",
            status="requires_input",
            last_verification_report="",
            last_error=SimpleNamespace(code="document_unverified_other"),
        )
        mock_client.return_value = SimpleNamespace(
            v1=SimpleNamespace(
                identity=SimpleNamespace(
                    verification_sessions=SimpleNamespace(
                        retrieve=lambda session_id, params=None, options=None: retrieve_stub
                    )
                )
            )
        )

        profile = StripeIdentityService.confirm_identity_verification(user=self.user)

        self.assertEqual(profile.id_verification_status, AdopterProfile.VerificationStatus.NOT_STARTED)
        self.assertEqual(profile.id_verification_last_error, "document_unverified_other")
