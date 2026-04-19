import json
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.test import override_settings
from rest_framework.test import APIClient

from adoption.models import AdopterProfile, WooferPayment


User = get_user_model()


def parse(resp):
    return json.loads(resp.content.decode("utf-8"))


class _CreateSessionStub:
    def __init__(self):
        self.created_params = None

    def create(self, params=None, options=None):
        self.created_params = params or {}
        return SimpleNamespace(
            id="cs_test_123",
            url="https://checkout.stripe.com/test-session",
        )


class _CreateSessionLongUrlStub(_CreateSessionStub):
    def create(self, params=None, options=None):
        self.created_params = params or {}
        return SimpleNamespace(
            id="cs_test_long_123",
            url=(
                "https://checkout.stripe.com/c/pay/"
                + ("a" * 260)
                + "?prefilled_email=amy%40example.com"
            ),
        )


class _RetrieveSessionStub:
    def __init__(self, *, payment_id):
        self.payment_id = str(payment_id)

    def retrieve(self, session_id, options=None):
        return SimpleNamespace(
            id=session_id,
            status="complete",
            payment_status="paid",
            payment_intent="pi_test_123",
            metadata={"payment_id": self.payment_id},
        )


@override_settings(
    STRIPE_SECRET_KEY="sk_test_123",
    WOOFER_FULL_VERIFICATION_PRICE_CENTS=1200,
    WOOFER_DONATION_AMOUNTS=[500, 1500, 3000],
)
class PaymentApiTests(TestCase):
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

    def test_payment_plan_catalog_is_public(self):
        response = self.client.get("/api/v1/payments/plans")

        self.assertEqual(response.status_code, 200)
        payload = parse(response)
        self.assertTrue(payload["ok"])
        self.assertIn("full_verification", payload["data"])
        self.assertIn("donations", payload["data"])

    @patch("adoption.services.woofer_payment_service.WooferPaymentService._stripe_client")
    def test_full_verification_checkout_creates_pending_payment(self, mock_client):
        create_stub = _CreateSessionStub()
        mock_client.return_value = SimpleNamespace(
            v1=SimpleNamespace(checkout=SimpleNamespace(sessions=create_stub))
        )
        self.client.force_authenticate(user=self.user)

        response = self.client.post(
            "/api/v1/payments/full-verification/checkout",
            {
                "success_url": "http://127.0.0.1:8001/account/verification/?payment=success&session_id={CHECKOUT_SESSION_ID}",
                "cancel_url": "http://127.0.0.1:8001/account/verification/?payment=cancelled",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        payload = parse(response)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["checkout_url"], "https://checkout.stripe.com/test-session")

        payment = WooferPayment.objects.get(kind=WooferPayment.Kind.FULL_VERIFICATION)
        self.assertEqual(payment.status, WooferPayment.Status.PENDING)
        self.assertEqual(payment.stripe_checkout_session_id, "cs_test_123")
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.verification_payment_status, AdopterProfile.VerificationPaymentStatus.NONE)
        self.assertEqual(self.profile.verification_access_status, AdopterProfile.VerificationAccessStatus.NOT_REQUESTED)
        self.assertEqual(create_stub.created_params["mode"], "payment")

    @patch("adoption.services.woofer_payment_service.WooferPaymentService._stripe_client")
    def test_confirm_marks_full_verification_payment_paid(self, mock_client):
        payment = WooferPayment.objects.create(
            profile=self.profile,
            kind=WooferPayment.Kind.FULL_VERIFICATION,
            amount_cents=1200,
            currency="usd",
            stripe_checkout_session_id="cs_test_123",
        )
        mock_client.return_value = SimpleNamespace(
            v1=SimpleNamespace(
                checkout=SimpleNamespace(
                    sessions=_RetrieveSessionStub(payment_id=payment.payment_id)
                )
            )
        )

        response = self.client.post(
            "/api/v1/payments/confirm",
            {"session_id": "cs_test_123"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        payload = parse(response)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["status"], "PAID")

        payment.refresh_from_db()
        self.profile.refresh_from_db()
        self.assertEqual(payment.status, WooferPayment.Status.PAID)
        self.assertEqual(self.profile.verification_payment_status, AdopterProfile.VerificationPaymentStatus.PAID)
        self.assertEqual(self.profile.verification_access_status, AdopterProfile.VerificationAccessStatus.ACTIVE)

    @override_settings(STRIPE_FULL_VERIFICATION_PRICE_ID="price_live_catalog")
    @patch("adoption.services.woofer_payment_service.WooferPaymentService._stripe_client")
    def test_full_verification_checkout_prefers_configured_stripe_price_id(self, mock_client):
        create_stub = _CreateSessionStub()
        mock_client.return_value = SimpleNamespace(
            v1=SimpleNamespace(checkout=SimpleNamespace(sessions=create_stub))
        )
        self.client.force_authenticate(user=self.user)

        response = self.client.post(
            "/api/v1/payments/full-verification/checkout",
            {
                "success_url": "http://127.0.0.1:8001/account/verification/?payment=success&session_id={CHECKOUT_SESSION_ID}",
                "cancel_url": "http://127.0.0.1:8001/account/verification/?payment=cancelled",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            create_stub.created_params["line_items"],
            [{"quantity": 1, "price": "price_live_catalog"}],
        )

    @patch("adoption.services.woofer_payment_service.WooferPaymentService._stripe_client")
    def test_full_verification_checkout_persists_long_checkout_url(self, mock_client):
        create_stub = _CreateSessionLongUrlStub()
        mock_client.return_value = SimpleNamespace(
            v1=SimpleNamespace(checkout=SimpleNamespace(sessions=create_stub))
        )
        self.client.force_authenticate(user=self.user)

        response = self.client.post(
            "/api/v1/payments/full-verification/checkout",
            {
                "success_url": "http://127.0.0.1:8001/account/verification/?payment=success&session_id={CHECKOUT_SESSION_ID}",
                "cancel_url": "http://127.0.0.1:8001/account/verification/?payment=cancelled",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        payment = WooferPayment.objects.get(kind=WooferPayment.Kind.FULL_VERIFICATION)
        self.assertGreater(len(payment.checkout_url), 200)

    @override_settings(STRIPE_DONATION_PRICE_IDS={500: "price_support_500"})
    @patch("adoption.services.woofer_payment_service.WooferPaymentService._stripe_client")
    def test_donation_checkout_prefers_configured_stripe_price_id(self, mock_client):
        create_stub = _CreateSessionStub()
        mock_client.return_value = SimpleNamespace(
            v1=SimpleNamespace(checkout=SimpleNamespace(sessions=create_stub))
        )

        response = self.client.post(
            "/api/v1/payments/donations/checkout",
            {
                "amount_cents": 500,
                "success_url": "http://127.0.0.1:8001/support/?payment=success&session_id={CHECKOUT_SESSION_ID}",
                "cancel_url": "http://127.0.0.1:8001/support/?payment=cancelled",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            create_stub.created_params["line_items"],
            [{"quantity": 1, "price": "price_support_500"}],
        )
