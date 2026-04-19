import json

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from unittest.mock import patch

from adoption.models import AdopterProfile, WooferPayment


User = get_user_model()


@override_settings(
    STRIPE_WEBHOOK_SECRET="whsec_test_123",
)
class StripeWebhookTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="amy@example.com",
            email="amy@example.com",
            password="pass1234",
            first_name="Amy",
            last_name="Rivera",
        )
        self.profile = AdopterProfile.objects.get_or_create(user=self.user)[0]

    @patch("adoption.api.views.stripe_webhooks.StripeWebhookService.construct_event")
    def test_identity_verified_webhook_updates_profile(self, mock_construct_event):
        self.profile.stripe_identity_verification_session_id = "vs_test_123"
        self.profile.save(update_fields=["stripe_identity_verification_session_id", "updated_at"])
        mock_construct_event.return_value = {
            "type": "identity.verification_session.verified",
            "data": {
                "object": {
                    "id": "vs_test_123",
                    "status": "verified",
                    "last_verification_report": "vr_test_123",
                    "metadata": {
                        "profile_user_id": str(self.user.id),
                    },
                }
            },
        }

        response = self.client.post(
            "/api/v1/stripe/webhook",
            data=json.dumps({"id": "evt_test"}),
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE="t=1,v1=test",
        )

        self.assertEqual(response.status_code, 200)
        self.profile.refresh_from_db()
        self.assertEqual(
            self.profile.id_verification_status,
            AdopterProfile.VerificationStatus.VERIFIED,
        )
        self.assertEqual(
            self.profile.id_verification_provider,
            AdopterProfile.IdentityVerificationProvider.STRIPE_IDENTITY,
        )
        self.assertIsNotNone(self.profile.id_verification_verified_at)

    @patch("adoption.api.views.stripe_webhooks.StripeWebhookService.construct_event")
    def test_checkout_completed_webhook_marks_packet_paid(self, mock_construct_event):
        payment = WooferPayment.objects.create(
            profile=self.profile,
            kind=WooferPayment.Kind.FULL_VERIFICATION,
            amount_cents=1200,
            currency="usd",
            stripe_checkout_session_id="cs_test_123",
        )
        mock_construct_event.return_value = {
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "id": "cs_test_123",
                    "status": "complete",
                    "payment_status": "paid",
                    "payment_intent": "pi_test_123",
                    "metadata": {
                        "payment_id": str(payment.payment_id),
                    },
                }
            },
        }

        response = self.client.post(
            "/api/v1/stripe/webhook",
            data=json.dumps({"id": "evt_test"}),
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE="t=1,v1=test",
        )

        self.assertEqual(response.status_code, 200)
        payment.refresh_from_db()
        self.profile.refresh_from_db()
        self.assertEqual(payment.status, WooferPayment.Status.PAID)
        self.assertEqual(
            self.profile.verification_payment_status,
            AdopterProfile.VerificationPaymentStatus.PAID,
        )
        self.assertEqual(
            self.profile.verification_access_status,
            AdopterProfile.VerificationAccessStatus.ACTIVE,
        )

    @patch("adoption.api.views.stripe_webhooks.StripeWebhookService.construct_event")
    def test_invalid_signature_returns_bad_request(self, mock_construct_event):
        from rest_framework.exceptions import ValidationError

        mock_construct_event.side_effect = ValidationError(
            {"webhook": ["Stripe webhook signature did not verify."]}
        )

        response = self.client.post(
            "/api/v1/stripe/webhook",
            data=json.dumps({"id": "evt_test"}),
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE="t=1,v1=bad",
        )

        self.assertEqual(response.status_code, 400)
