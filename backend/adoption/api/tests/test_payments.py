import json
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.test import override_settings
from rest_framework.test import APIClient

from adoption.models import (
    AdopterProfile,
    Application,
    ApplicationPaymentRequest,
    Organization,
    Pet,
    WooferPayment,
)
from adoption.services.organization_connect_service import OrganizationConnectService
from adoption.services.organization_connect_service import StripeConnectApiError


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


class _RetrieveApplicationPaymentSessionStub:
    def __init__(self, *, payment_request_id):
        self.payment_request_id = str(payment_request_id)

    def retrieve(self, session_id, options=None):
        return SimpleNamespace(
            id=session_id,
            status="complete",
            payment_status="paid",
            payment_intent="pi_app_test_123",
            metadata={"payment_request_id": self.payment_request_id},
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


@override_settings(
    STRIPE_SECRET_KEY="sk_test_123",
)
class ApplicationPaymentApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="maya@example.com",
            email="maya@example.com",
            password="pass1234",
            first_name="Maya",
            last_name="Stone",
        )
        self.org = Organization.objects.create(
            source="TEST",
            source_org_id="org-1",
            name="Paws Rescue",
            contact_email="hello@example.org",
            location="Los Angeles, CA",
            stripe_connected_account_id="acct_connected_123",
            stripe_connect_status=Organization.ConnectStatus.READY,
            stripe_connect_transfers_enabled=True,
            stripe_connect_payouts_enabled=True,
        )
        self.pet = Pet.objects.create(
            source="TEST",
            external_id="pet-1",
            organization=self.org,
            name="Riley",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
        )
        self.application = Application.objects.create(
            user=self.user,
            pet=self.pet,
            organization=self.org,
            payload={"message": "Happy to adopt."},
            profile_snapshot={},
            handoff_payload={},
        )
        self.payment_request = ApplicationPaymentRequest.objects.create(
            application=self.application,
            title="Adoption payment",
            adoption_fee_cents=20000,
            woofer_fee_cents=1000,
            total_cents=21000,
            currency="usd",
        )

    @patch("adoption.services.application_payment_request_service.ApplicationPaymentRequestService._stripe_client")
    def test_application_payment_checkout_uses_destination_charge_with_platform_fee(self, mock_client):
        create_stub = _CreateSessionStub()
        mock_client.return_value = SimpleNamespace(
            v1=SimpleNamespace(checkout=SimpleNamespace(sessions=create_stub))
        )
        self.client.force_authenticate(user=self.user)

        response = self.client.post(
            f"/api/v1/applications/payment-requests/{self.payment_request.payment_request_id}/checkout",
            {
                "success_url": "http://127.0.0.1:8001/applications/test/?payment=success&session_id={CHECKOUT_SESSION_ID}",
                "cancel_url": "http://127.0.0.1:8001/applications/test/?msg=payment_cancelled",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        payload = parse(response)
        self.assertTrue(payload["ok"])
        params = create_stub.created_params
        self.assertEqual(params["line_items"][0]["price_data"]["unit_amount"], 21000)
        self.assertEqual(
            params["payment_intent_data"]["application_fee_amount"],
            1000,
        )
        self.assertEqual(
            params["payment_intent_data"]["transfer_data"]["destination"],
            "acct_connected_123",
        )

    @patch("adoption.services.application_payment_request_service.ApplicationPaymentRequestService._stripe_client")
    def test_confirm_marks_application_payment_paid(self, mock_client):
        self.payment_request.stripe_checkout_session_id = "cs_app_123"
        self.payment_request.save(update_fields=["stripe_checkout_session_id", "updated_at"])
        mock_client.return_value = SimpleNamespace(
            v1=SimpleNamespace(
                checkout=SimpleNamespace(
                    sessions=_RetrieveApplicationPaymentSessionStub(
                        payment_request_id=self.payment_request.payment_request_id
                    )
                )
            )
        )

        response = self.client.post(
            "/api/v1/applications/payments/confirm",
            {"session_id": "cs_app_123"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        payload = parse(response)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["status"], "PAID")
        self.payment_request.refresh_from_db()
        self.assertEqual(self.payment_request.status, ApplicationPaymentRequest.Status.PAID)

    def test_org_cannot_create_payment_request_until_payouts_are_ready(self):
        self.org.stripe_connect_status = Organization.ConnectStatus.ACTION_REQUIRED
        self.org.stripe_connect_transfers_enabled = False
        self.org.stripe_connect_payouts_enabled = False
        self.org.save(
            update_fields=[
                "stripe_connect_status",
                "stripe_connect_transfers_enabled",
                "stripe_connect_payouts_enabled",
                "updated_at",
            ]
        )

        response = self.client.post(
            f"/api/v1/applications/{self.application.application_id}/org/{self.application.organization_access_token}/payment-requests",
            {
                "title": "Adoption payment",
                "instructions": "This covers Riley's adoption fee.",
                "adoption_fee_cents": 20000,
                "currency": "usd",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        payload = parse(response)
        self.assertFalse(payload["ok"])
        self.assertIn(
            "Finish Woofer payouts in Stripe before sending an adoption payment request.",
            payload["error"]["details"]["payment"][0],
        )


class OrganizationConnectApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="org@example.com",
            email="org@example.com",
            password="pass1234",
        )
        self.org = Organization.objects.create(
            source="TEST",
            source_org_id="org-connect-1",
            name="Downtown Rescue",
            contact_email="hello@downtown.example",
            location="Los Angeles, CA",
        )
        self.pet = Pet.objects.create(
            source="TEST",
            external_id="pet-connect-1",
            organization=self.org,
            name="Nori",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
        )
        self.application = Application.objects.create(
            user=self.user,
            pet=self.pet,
            organization=self.org,
            payload={"message": "Happy to help."},
            profile_snapshot={},
            handoff_payload={},
        )

    @patch(
        "adoption.services.organization_connect_service.OrganizationConnectService.apply_account_snapshot"
    )
    @patch(
        "adoption.services.organization_connect_service.OrganizationConnectService._request_json"
    )
    def test_create_connected_account_does_not_send_requirements_collector(
        self,
        mock_request_json,
        mock_apply_snapshot,
    ):
        mock_request_json.return_value = {"id": "acct_connected_789"}
        mock_apply_snapshot.return_value = self.org

        OrganizationConnectService._create_connected_account(self.org)

        _, kwargs = mock_request_json.call_args
        payload = kwargs["payload"]
        responsibilities = payload["defaults"]["responsibilities"]
        self.assertEqual(responsibilities["fees_collector"], "application")
        self.assertEqual(responsibilities["losses_collector"], "application")
        self.assertNotIn("requirements_collector", responsibilities)

    @patch(
        "adoption.services.organization_connect_service.OrganizationConnectService.apply_v1_account_snapshot"
    )
    @patch(
        "adoption.services.organization_connect_service.OrganizationConnectService._request_json"
    )
    def test_create_connected_account_falls_back_to_v1_when_accounts_v2_unavailable(
        self,
        mock_request_json,
        mock_apply_v1_snapshot,
    ):
        mock_request_json.side_effect = [
            StripeConnectApiError(
                "Accounts v2 is not enabled for your platform.",
                status_code=400,
            ),
            {"id": "acct_connected_v1"},
        ]
        mock_apply_v1_snapshot.return_value = self.org

        OrganizationConnectService._create_connected_account(self.org)

        self.assertEqual(mock_request_json.call_args_list[0].args[1], "/v2/core/accounts")
        self.assertEqual(mock_request_json.call_args_list[1].args[1], "/v1/accounts")
        fallback_kwargs = mock_request_json.call_args_list[1].kwargs
        self.assertTrue(fallback_kwargs["form_encoded"])
        payload = fallback_kwargs["payload"]
        self.assertEqual(payload["controller[stripe_dashboard][type]"], "express")
        self.assertEqual(payload["controller[fees][payer]"], "application")
        self.assertEqual(payload["controller[losses][payments]"], "application")
        self.assertTrue(payload["capabilities[transfers][requested]"])

    @patch(
        "adoption.services.organization_connect_service.OrganizationConnectService.sync_organization"
    )
    @patch(
        "adoption.services.organization_connect_service.OrganizationConnectService._request_json"
    )
    def test_create_onboarding_link_falls_back_to_v1_account_link_when_accounts_v2_unavailable(
        self,
        mock_request_json,
        mock_sync,
    ):
        self.org.stripe_connected_account_id = "acct_connected_456"
        self.org.stripe_connect_status = Organization.ConnectStatus.ACTION_REQUIRED
        self.org.save(
            update_fields=[
                "stripe_connected_account_id",
                "stripe_connect_status",
                "updated_at",
            ]
        )
        mock_sync.return_value = self.org
        mock_request_json.side_effect = [
            StripeConnectApiError(
                "Accounts v2 is not enabled for your platform.",
                status_code=400,
            ),
            {"url": "https://connect.stripe.com/setup/test"},
        ]

        result = OrganizationConnectService.create_onboarding_link_for_org(
            application_id=self.application.application_id,
            token=self.application.organization_access_token,
        )

        self.assertEqual(result["onboarding_url"], "https://connect.stripe.com/setup/test")
        self.assertEqual(result["link_type"], "account_onboarding")
        self.assertEqual(mock_request_json.call_args_list[0].args[1], "/v2/core/account_links")
        self.assertEqual(mock_request_json.call_args_list[1].args[1], "/v1/account_links")
        fallback_payload = mock_request_json.call_args_list[1].kwargs["payload"]
        self.assertEqual(fallback_payload["type"], "account_onboarding")

    @patch(
        "adoption.services.organization_connect_service.OrganizationConnectService.sync_organization"
    )
    @patch(
        "adoption.services.organization_connect_service.OrganizationConnectService._request_json"
    )
    def test_ready_account_falls_back_to_v1_login_link_when_accounts_v2_unavailable(
        self,
        mock_request_json,
        mock_sync,
    ):
        self.org.stripe_connected_account_id = "acct_connected_456"
        self.org.stripe_connect_status = Organization.ConnectStatus.READY
        self.org.stripe_connect_transfers_enabled = True
        self.org.stripe_connect_payouts_enabled = True
        self.org.save(
            update_fields=[
                "stripe_connected_account_id",
                "stripe_connect_status",
                "stripe_connect_transfers_enabled",
                "stripe_connect_payouts_enabled",
                "updated_at",
            ]
        )
        mock_sync.return_value = self.org
        mock_request_json.side_effect = [
            StripeConnectApiError(
                "Accounts v2 is not enabled for your platform.",
                status_code=400,
            ),
            {"url": "https://connect.stripe.com/express/test"},
        ]

        result = OrganizationConnectService.create_onboarding_link_for_org(
            application_id=self.application.application_id,
            token=self.application.organization_access_token,
        )

        self.assertEqual(result["onboarding_url"], "https://connect.stripe.com/express/test")
        self.assertEqual(result["link_type"], "login_link")
        self.assertEqual(
            mock_request_json.call_args_list[1].args[1],
            "/v1/accounts/acct_connected_456/login_links",
        )

    @patch(
        "adoption.api.views.application_hub.OrganizationConnectService.create_onboarding_link_for_org"
    )
    def test_org_connect_onboarding_endpoint_returns_link(self, mock_create_link):
        mock_create_link.return_value = {
            "account_id": "acct_connected_456",
            "organization_id": str(self.org.organization_id),
            "onboarding_url": "https://connect.stripe.com/setup/test",
            "link_type": "account_onboarding",
            "status": Organization.ConnectStatus.ONBOARDING,
        }

        response = self.client.post(
            f"/api/v1/applications/{self.application.application_id}/org/{self.application.organization_access_token}/connect/onboarding",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        payload = parse(response)
        self.assertTrue(payload["ok"])
        self.assertEqual(
            payload["data"]["onboarding_url"],
            "https://connect.stripe.com/setup/test",
        )

    @patch("adoption.api.views.application_hub.OrganizationConnectService.sync_for_org")
    def test_org_connect_sync_endpoint_returns_portal_state(self, mock_sync):
        self.org.stripe_connected_account_id = "acct_connected_456"
        self.org.stripe_connect_status = Organization.ConnectStatus.READY
        self.org.stripe_connect_transfers_enabled = True
        self.org.stripe_connect_payouts_enabled = True
        self.org.save(
            update_fields=[
                "stripe_connected_account_id",
                "stripe_connect_status",
                "stripe_connect_transfers_enabled",
                "stripe_connect_payouts_enabled",
                "updated_at",
            ]
        )
        mock_sync.return_value = self.org

        response = self.client.post(
            f"/api/v1/applications/{self.application.application_id}/org/{self.application.organization_access_token}/connect/sync",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        payload = parse(response)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["status"], Organization.ConnectStatus.READY)
        self.assertTrue(payload["data"]["ready_for_payments"])
