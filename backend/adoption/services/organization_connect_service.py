from __future__ import annotations

from typing import Any

import requests
from django.conf import settings
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from adoption.models import Application, Organization
from adoption.services.application_hub_service import ApplicationHubService


class StripeConnectApiError(Exception):
    def __init__(
        self,
        message: str,
        *,
        status_code: int = 0,
        code: str = "",
        error_type: str = "",
        payload: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = str(message or "").strip()
        self.status_code = int(status_code or 0)
        self.code = str(code or "").strip()
        self.error_type = str(error_type or "").strip()
        self.payload = payload or {}


class OrganizationConnectService:
    STRIPE_BASE_URL = "https://api.stripe.com"
    INCLUDE_PARAMS = [
        ("include", "configuration.recipient"),
        ("include", "requirements"),
        ("include", "future_requirements"),
    ]

    @staticmethod
    def _api_key() -> str:
        api_key = str(getattr(settings, "STRIPE_SECRET_KEY", "") or "").strip()
        if not api_key:
            raise ValidationError(
                {"payment": ["Woofer payouts are not configured yet."]}
            )
        return api_key

    @staticmethod
    def _headers(*, include_json_content_type: bool = True) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {OrganizationConnectService._api_key()}",
            "Stripe-Version": str(
                getattr(settings, "STRIPE_API_VERSION", "2026-02-25.clover")
                or "2026-02-25.clover"
            ).strip(),
        }
        if include_json_content_type:
            headers["Content-Type"] = "application/json"
        return headers

    @staticmethod
    def _session() -> requests.Session:
        session = requests.Session()
        session.trust_env = bool(
            getattr(settings, "WOOFER_STRIPE_USE_ENV_PROXY", False)
        )
        return session

    @staticmethod
    def _request_json(
        method: str,
        path: str,
        *,
        payload: dict[str, Any] | None = None,
        params: list[tuple[str, str]] | None = None,
        form_encoded: bool = False,
    ) -> dict[str, Any]:
        url = f"{OrganizationConnectService.STRIPE_BASE_URL}{path}"
        headers = OrganizationConnectService._headers(
            include_json_content_type=not form_encoded
        )
        request_kwargs: dict[str, Any] = {
            "headers": headers,
            "params": params,
            "timeout": 20,
        }
        if payload is not None:
            if form_encoded:
                request_kwargs["data"] = payload
            else:
                request_kwargs["json"] = payload
        try:
            response = OrganizationConnectService._session().request(
                method.upper(),
                url,
                **request_kwargs,
            )
        except requests.RequestException as exc:
            raise StripeConnectApiError(
                "Woofer could not reach Stripe Connect right now."
            ) from exc

        try:
            body = response.json()
        except ValueError:
            body = {}

        if response.status_code >= 400:
            error = body.get("error") or {}
            message = (
                error.get("message")
                or "Stripe Connect could not complete that organization setup step."
            )
            raise StripeConnectApiError(
                message,
                status_code=response.status_code,
                code=str(error.get("code") or ""),
                error_type=str(error.get("type") or ""),
                payload=body,
            )
        return body

    @staticmethod
    def _raise_user_error(exc: StripeConnectApiError) -> None:
        raise ValidationError({"payment": [exc.message]}) from exc

    @staticmethod
    def _accounts_v2_unavailable(exc: StripeConnectApiError) -> bool:
        message = exc.message.lower()
        return "accounts v2 is not enabled" in message

    @staticmethod
    def _safe_list(values) -> list:
        if isinstance(values, list):
            return values
        return []

    @staticmethod
    def _capability_status(capability: dict | None) -> str:
        return str((capability or {}).get("status") or "").strip().lower()

    @staticmethod
    def _detail_copy(label: str, detail: dict | None) -> str:
        detail = detail or {}
        code = str(detail.get("code") or "").strip().lower()
        resolution = str(detail.get("resolution") or "").strip().lower()
        if resolution == "provide_info":
            return f"Stripe still needs more information before {label.lower()} can go live."
        if resolution == "contact_stripe":
            return f"Stripe asked the rescue to contact support before {label.lower()} can go live."
        if code == "requirements_pending_verification":
            return f"Stripe is still reviewing the rescue details for {label.lower()}."
        if code == "determining_status":
            return f"Stripe is still determining whether {label.lower()} is ready."
        if code == "restricted_other":
            return f"Stripe has another restriction in place before {label.lower()} can go live."
        return f"Stripe still needs attention before {label.lower()} can go live."

    @staticmethod
    def _requirement_messages(account_payload: dict[str, Any]) -> list[str]:
        messages: list[str] = []
        recipient = ((account_payload.get("configuration") or {}).get("recipient") or {})
        stripe_balance = ((recipient.get("capabilities") or {}).get("stripe_balance") or {})
        for key, label in (
            ("stripe_transfers", "Woofer transfers"),
            ("payouts", "rescue payouts"),
        ):
            capability = stripe_balance.get(key) or {}
            for detail in OrganizationConnectService._safe_list(
                capability.get("status_details")
            ):
                message = OrganizationConnectService._detail_copy(label, detail)
                if message not in messages:
                    messages.append(message)

        requirements = account_payload.get("requirements") or {}
        for entry in OrganizationConnectService._safe_list(
            requirements.get("entries")
        )[:5]:
            field_name = str(
                entry.get("field")
                or entry.get("requirement")
                or entry.get("name")
                or ""
            ).strip()
            if not field_name:
                continue
            message = (
                "Stripe still needs "
                + field_name.replace("_", " ").replace(".", " / ")
                + "."
            )
            if message not in messages:
                messages.append(message)

        return messages

    @staticmethod
    def _v1_requirement_messages(account_payload: dict[str, Any]) -> list[str]:
        messages: list[str] = []
        seen: set[str] = set()

        def append_field_message(field_name: str) -> None:
            normalized = str(field_name or "").strip()
            if not normalized:
                return
            message = (
                "Stripe still needs "
                + normalized.replace("_", " ").replace(".", " / ")
                + "."
            )
            if message not in seen:
                seen.add(message)
                messages.append(message)

        requirements = account_payload.get("requirements") or {}
        future_requirements = account_payload.get("future_requirements") or {}
        for bucket_source in (requirements, future_requirements):
            for bucket_name in (
                "currently_due",
                "past_due",
                "pending_verification",
                "eventually_due",
            ):
                for field_name in OrganizationConnectService._safe_list(
                    bucket_source.get(bucket_name)
                )[:5]:
                    append_field_message(str(field_name))

        disabled_reason = str(requirements.get("disabled_reason") or "").strip()
        if disabled_reason:
            friendly = (
                "Stripe still needs attention before Woofer payouts can go live."
            )
            if friendly not in seen:
                messages.append(friendly)

        return messages[:5]

    @staticmethod
    def _derive_status(
        *,
        account_id: str,
        transfers_status: str,
        payouts_status: str,
        requirement_messages: list[str],
    ) -> str:
        if not account_id:
            return Organization.ConnectStatus.NOT_STARTED
        if transfers_status == "active" and payouts_status == "active":
            return Organization.ConnectStatus.READY
        if "restricted" in {transfers_status, payouts_status} or requirement_messages:
            return Organization.ConnectStatus.ACTION_REQUIRED
        return Organization.ConnectStatus.ONBOARDING

    @staticmethod
    def apply_account_snapshot(
        organization: Organization,
        account_payload: dict[str, Any],
    ) -> Organization:
        recipient = ((account_payload.get("configuration") or {}).get("recipient") or {})
        stripe_balance = ((recipient.get("capabilities") or {}).get("stripe_balance") or {})
        transfers = stripe_balance.get("stripe_transfers") or {}
        payouts = stripe_balance.get("payouts") or {}
        requirement_messages = OrganizationConnectService._requirement_messages(
            account_payload
        )
        account_id = str(account_payload.get("id") or "").strip()
        transfers_status = OrganizationConnectService._capability_status(transfers)
        payouts_status = OrganizationConnectService._capability_status(payouts)
        status = OrganizationConnectService._derive_status(
            account_id=account_id,
            transfers_status=transfers_status,
            payouts_status=payouts_status,
            requirement_messages=requirement_messages,
        )

        organization.stripe_connected_account_id = account_id
        organization.stripe_connect_status = status
        organization.stripe_connect_requirements = requirement_messages
        organization.stripe_connect_details_submitted = bool(
            account_payload.get("details_submitted")
        )
        organization.stripe_connect_transfers_enabled = transfers_status == "active"
        organization.stripe_connect_payouts_enabled = payouts_status == "active"
        organization.stripe_connect_last_checked_at = timezone.now()
        organization.stripe_connect_last_error = (
            requirement_messages[0] if requirement_messages else ""
        )
        if account_id and organization.stripe_connect_onboarding_started_at is None:
            organization.stripe_connect_onboarding_started_at = timezone.now()
        if status == Organization.ConnectStatus.READY:
            organization.stripe_connect_ready_at = (
                organization.stripe_connect_ready_at or timezone.now()
            )
        else:
            organization.stripe_connect_ready_at = None

        organization.save(
            update_fields=[
                "stripe_connected_account_id",
                "stripe_connect_status",
                "stripe_connect_requirements",
                "stripe_connect_details_submitted",
                "stripe_connect_transfers_enabled",
                "stripe_connect_payouts_enabled",
                "stripe_connect_last_checked_at",
                "stripe_connect_onboarding_started_at",
                "stripe_connect_ready_at",
                "stripe_connect_last_error",
                "updated_at",
            ]
        )
        return organization

    @staticmethod
    def apply_v1_account_snapshot(
        organization: Organization,
        account_payload: dict[str, Any],
    ) -> Organization:
        capabilities = account_payload.get("capabilities") or {}
        transfers_status = str(capabilities.get("transfers") or "").strip().lower()
        payouts_enabled = bool(account_payload.get("payouts_enabled"))
        requirement_messages = OrganizationConnectService._v1_requirement_messages(
            account_payload
        )
        account_id = str(account_payload.get("id") or "").strip()
        status = OrganizationConnectService._derive_status(
            account_id=account_id,
            transfers_status=transfers_status,
            payouts_status="active" if payouts_enabled else "inactive",
            requirement_messages=requirement_messages,
        )

        organization.stripe_connected_account_id = account_id
        organization.stripe_connect_status = status
        organization.stripe_connect_requirements = requirement_messages
        organization.stripe_connect_details_submitted = bool(
            account_payload.get("details_submitted")
        )
        organization.stripe_connect_transfers_enabled = transfers_status == "active"
        organization.stripe_connect_payouts_enabled = payouts_enabled
        organization.stripe_connect_last_checked_at = timezone.now()
        organization.stripe_connect_last_error = (
            requirement_messages[0] if requirement_messages else ""
        )
        if account_id and organization.stripe_connect_onboarding_started_at is None:
            organization.stripe_connect_onboarding_started_at = timezone.now()
        if status == Organization.ConnectStatus.READY:
            organization.stripe_connect_ready_at = (
                organization.stripe_connect_ready_at or timezone.now()
            )
        else:
            organization.stripe_connect_ready_at = None

        organization.save(
            update_fields=[
                "stripe_connected_account_id",
                "stripe_connect_status",
                "stripe_connect_requirements",
                "stripe_connect_details_submitted",
                "stripe_connect_transfers_enabled",
                "stripe_connect_payouts_enabled",
                "stripe_connect_last_checked_at",
                "stripe_connect_onboarding_started_at",
                "stripe_connect_ready_at",
                "stripe_connect_last_error",
                "updated_at",
            ]
        )
        return organization

    @staticmethod
    def sync_organization(organization: Organization) -> Organization:
        account_id = str(organization.stripe_connected_account_id or "").strip()
        if not account_id:
            organization.stripe_connect_status = Organization.ConnectStatus.NOT_STARTED
            organization.stripe_connect_requirements = []
            organization.stripe_connect_last_checked_at = timezone.now()
            organization.stripe_connect_last_error = ""
            organization.stripe_connect_details_submitted = False
            organization.stripe_connect_transfers_enabled = False
            organization.stripe_connect_payouts_enabled = False
            organization.stripe_connect_ready_at = None
            organization.save(
                update_fields=[
                    "stripe_connect_status",
                    "stripe_connect_requirements",
                    "stripe_connect_last_checked_at",
                    "stripe_connect_last_error",
                    "stripe_connect_details_submitted",
                    "stripe_connect_transfers_enabled",
                    "stripe_connect_payouts_enabled",
                    "stripe_connect_ready_at",
                    "updated_at",
                ]
            )
            return organization

        try:
            account_payload = OrganizationConnectService._request_json(
                "GET",
                f"/v2/core/accounts/{account_id}",
                params=OrganizationConnectService.INCLUDE_PARAMS,
            )
            return OrganizationConnectService.apply_account_snapshot(
                organization,
                account_payload,
            )
        except StripeConnectApiError as exc:
            if not OrganizationConnectService._accounts_v2_unavailable(exc):
                OrganizationConnectService._raise_user_error(exc)
            account_payload = OrganizationConnectService._request_json(
                "GET",
                f"/v1/accounts/{account_id}",
                form_encoded=True,
            )
            return OrganizationConnectService.apply_v1_account_snapshot(
                organization,
                account_payload,
            )

    @staticmethod
    def _create_connected_account_v1(organization: Organization) -> Organization:
        payload: dict[str, Any] = {
            "email": str(organization.contact_email or "").strip() or None,
            "controller[fees][payer]": "application",
            "controller[losses][payments]": "application",
            "controller[stripe_dashboard][type]": "express",
            "capabilities[transfers][requested]": True,
            "business_profile[product_description]": (
                "Pet adoption and rescue services handled through Woofer."
            ),
        }
        business_url = str(organization.adoption_url or "").strip()
        if business_url:
            payload["business_profile[url]"] = business_url
        if not payload["email"]:
            payload.pop("email")

        account_payload = OrganizationConnectService._request_json(
            "POST",
            "/v1/accounts",
            payload=payload,
            form_encoded=True,
        )
        organization.stripe_connect_onboarding_started_at = timezone.now()
        return OrganizationConnectService.apply_v1_account_snapshot(
            organization,
            account_payload,
        )

    @staticmethod
    def _create_connected_account(organization: Organization) -> Organization:
        payload: dict[str, Any] = {
            "contact_email": str(organization.contact_email or "").strip() or None,
            "display_name": str(organization.name or "").strip() or "Woofer rescue",
            "dashboard": "none",
            "defaults": {
                "currency": str(
                    getattr(settings, "WOOFER_PAYMENT_CURRENCY", "usd") or "usd"
                ).strip(),
                "locales": ["en-US"],
                "responsibilities": {
                    "fees_collector": "application",
                    "losses_collector": "application",
                },
                "profile": {
                    "doing_business_as": str(organization.name or "").strip()
                    or "Woofer rescue",
                    "product_description": "Pet adoption and rescue services handled through Woofer.",
                },
            },
            "configuration": {
                "recipient": {
                    "capabilities": {
                        "stripe_balance": {
                            "stripe_transfers": {
                                "requested": True,
                            }
                        }
                    }
                }
            },
            "include": [
                "configuration.recipient",
                "requirements",
                "future_requirements",
            ],
        }
        business_url = str(organization.adoption_url or "").strip()
        if business_url:
            payload["defaults"]["profile"]["business_url"] = business_url
        if not payload["contact_email"]:
            payload.pop("contact_email")

        try:
            account_payload = OrganizationConnectService._request_json(
                "POST",
                "/v2/core/accounts",
                payload=payload,
            )
            organization.stripe_connect_onboarding_started_at = timezone.now()
            return OrganizationConnectService.apply_account_snapshot(
                organization,
                account_payload,
            )
        except StripeConnectApiError as exc:
            if not OrganizationConnectService._accounts_v2_unavailable(exc):
                OrganizationConnectService._raise_user_error(exc)
            return OrganizationConnectService._create_connected_account_v1(organization)

    @staticmethod
    def _portal_base_url() -> str:
        return str(
            getattr(settings, "WOOFER_PUBLIC_WEB_BASE_URL", "http://127.0.0.1:8001")
            or "http://127.0.0.1:8001"
        ).rstrip("/")

    @staticmethod
    def _portal_path(application: Application) -> str:
        return (
            f"/applications/respond/{application.application_id}/"
            f"{application.organization_access_token}/"
        )

    @staticmethod
    def _account_link_type(organization: Organization) -> str:
        if organization.stripe_connect_status == Organization.ConnectStatus.READY:
            return "account_update"
        return "account_onboarding"

    @staticmethod
    def _create_onboarding_link_v1(
        *,
        application: Application,
        organization: Organization,
    ) -> dict[str, Any]:
        base = OrganizationConnectService._portal_base_url()
        portal_path = OrganizationConnectService._portal_path(application)
        refresh_url = f"{base}{portal_path}payouts/connect/"
        return_url = f"{base}{portal_path}?connect=return"

        if organization.stripe_connect_status == Organization.ConnectStatus.READY:
            link_payload = OrganizationConnectService._request_json(
                "POST",
                f"/v1/accounts/{organization.stripe_connected_account_id}/login_links",
                payload={},
                form_encoded=True,
            )
            link_type = "login_link"
        else:
            link_payload = OrganizationConnectService._request_json(
                "POST",
                "/v1/account_links",
                payload={
                    "account": organization.stripe_connected_account_id,
                    "type": "account_onboarding",
                    "refresh_url": refresh_url,
                    "return_url": return_url,
                    "collection_options[fields]": "eventually_due",
                    "collection_options[future_requirements]": "include",
                },
                form_encoded=True,
            )
            link_type = "account_onboarding"

        if organization.stripe_connect_onboarding_started_at is None:
            organization.stripe_connect_onboarding_started_at = timezone.now()
            organization.save(
                update_fields=[
                    "stripe_connect_onboarding_started_at",
                    "updated_at",
                ]
            )
        return {
            "account_id": organization.stripe_connected_account_id,
            "organization_id": str(organization.organization_id),
            "onboarding_url": str(link_payload.get("url") or "").strip(),
            "link_type": link_type,
            "status": organization.stripe_connect_status,
        }

    @staticmethod
    def create_onboarding_link_for_org(
        *,
        application_id,
        token: str,
    ) -> dict[str, Any]:
        application = ApplicationHubService.get_org_application(
            application_id=application_id,
            token=token,
        )
        organization = application.organization
        if not str(organization.stripe_connected_account_id or "").strip():
            organization = OrganizationConnectService._create_connected_account(
                organization
            )
        else:
            organization = OrganizationConnectService.sync_organization(organization)

        base = OrganizationConnectService._portal_base_url()
        portal_path = OrganizationConnectService._portal_path(application)
        refresh_url = f"{base}{portal_path}payouts/connect/"
        return_url = f"{base}{portal_path}?connect=return"
        link_type = OrganizationConnectService._account_link_type(organization)
        payload = {
            "account": organization.stripe_connected_account_id,
            "use_case": {
                "type": link_type,
                link_type: {
                    "configurations": ["recipient"],
                    "refresh_url": refresh_url,
                    "return_url": return_url,
                    "collection_options": {
                        "fields": "eventually_due",
                        "future_requirements": "include",
                    },
                },
            },
        }
        try:
            link_payload = OrganizationConnectService._request_json(
                "POST",
                "/v2/core/account_links",
                payload=payload,
            )
            if organization.stripe_connect_onboarding_started_at is None:
                organization.stripe_connect_onboarding_started_at = timezone.now()
                organization.save(
                    update_fields=[
                        "stripe_connect_onboarding_started_at",
                        "updated_at",
                    ]
                )
            return {
                "account_id": organization.stripe_connected_account_id,
                "organization_id": str(organization.organization_id),
                "onboarding_url": str(link_payload.get("url") or "").strip(),
                "link_type": link_type,
                "status": organization.stripe_connect_status,
            }
        except StripeConnectApiError as exc:
            if not OrganizationConnectService._accounts_v2_unavailable(exc):
                OrganizationConnectService._raise_user_error(exc)
            return OrganizationConnectService._create_onboarding_link_v1(
                application=application,
                organization=organization,
            )

    @staticmethod
    def sync_for_org(*, application_id, token: str) -> Organization:
        application = ApplicationHubService.get_org_application(
            application_id=application_id,
            token=token,
        )
        return OrganizationConnectService.sync_organization(application.organization)

    @staticmethod
    def ready_for_payments(organization: Organization) -> bool:
        return bool(
            str(organization.stripe_connected_account_id or "").strip()
            and organization.stripe_connect_status == Organization.ConnectStatus.READY
            and organization.stripe_connect_transfers_enabled
            and organization.stripe_connect_payouts_enabled
        )

    @staticmethod
    def assert_payment_ready(organization: Organization) -> None:
        if OrganizationConnectService.ready_for_payments(organization):
            return
        raise ValidationError(
            {
                "payment": [
                    "Finish Woofer payouts in Stripe before sending an adoption payment request."
                ]
            }
        )

    @staticmethod
    def build_portal_state(organization: Organization) -> dict[str, Any]:
        status = str(
            organization.stripe_connect_status
            or Organization.ConnectStatus.NOT_STARTED
        ).strip()
        ready = OrganizationConnectService.ready_for_payments(organization)
        labels = {
            Organization.ConnectStatus.NOT_STARTED: "Not started",
            Organization.ConnectStatus.ONBOARDING: "Stripe onboarding in progress",
            Organization.ConnectStatus.ACTION_REQUIRED: "More payout details needed",
            Organization.ConnectStatus.READY: "Woofer payouts ready",
        }
        summaries = {
            Organization.ConnectStatus.NOT_STARTED: "Set up Woofer payouts so adoption payments can stay inside this application thread.",
            Organization.ConnectStatus.ONBOARDING: "Stripe onboarding has started. Finish the rescue payout setup so Woofer can route adoption funds correctly.",
            Organization.ConnectStatus.ACTION_REQUIRED: "Stripe still needs a few details before Woofer can route adoption payments to this rescue.",
            Organization.ConnectStatus.READY: "Woofer can now collect adoption payments and route the rescue share through Stripe.",
        }
        cta_labels = {
            Organization.ConnectStatus.NOT_STARTED: "Set up Woofer payouts",
            Organization.ConnectStatus.ONBOARDING: "Finish Stripe onboarding",
            Organization.ConnectStatus.ACTION_REQUIRED: "Update payout details",
            Organization.ConnectStatus.READY: "Update payout details",
        }
        return {
            "status": status,
            "label": labels.get(status, "Not started"),
            "summary": summaries.get(
                status,
                "Set up Woofer payouts so adoption payments can stay inside this application thread.",
            ),
            "cta_label": cta_labels.get(status, "Set up Woofer payouts"),
            "ready_for_payments": ready,
            "payment_requests_enabled": ready,
            "connected_account_id": str(
                organization.stripe_connected_account_id or ""
            ).strip(),
            "requirements": organization.stripe_connect_requirements or [],
            "last_checked_at": organization.stripe_connect_last_checked_at,
            "ready_at": organization.stripe_connect_ready_at,
            "last_error": str(organization.stripe_connect_last_error or "").strip(),
        }
