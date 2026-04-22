from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from adoption.models import ApplicationMessage, ApplicationPaymentRequest
from adoption.services.application_hub_service import ApplicationHubService
from adoption.services.organization_connect_service import OrganizationConnectService
from adoption.services.stripe_client_service import StripeClientService


class ApplicationPaymentRequestService:
    WOOFER_FEE_RATE = Decimal("0.05")

    @staticmethod
    def _stripe_client():
        return StripeClientService.build_client()

    @staticmethod
    def calculate_woofer_fee_cents(adoption_fee_cents: int) -> int:
        safe_amount = max(int(adoption_fee_cents or 0), 0)
        if safe_amount <= 0:
            return 0
        return int(
            (Decimal(safe_amount) * ApplicationPaymentRequestService.WOOFER_FEE_RATE)
            .quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        )

    @staticmethod
    def _ensure_positive_amount(amount_cents: int) -> int:
        safe_amount = int(amount_cents or 0)
        if safe_amount <= 0:
            raise ValidationError(
                {"adoption_fee_cents": ["Set a positive adoption payment amount before sending it through Woofer."]}
            )
        return safe_amount

    @staticmethod
    def create_for_org(
        *,
        application_id,
        token: str,
        adoption_fee_cents: int,
        instructions: str = "",
        title: str = "",
        currency: str = "usd",
    ) -> ApplicationPaymentRequest:
        application = ApplicationHubService.get_org_application(
            application_id=application_id,
            token=token,
        )
        OrganizationConnectService.assert_payment_ready(application.organization)
        safe_amount = ApplicationPaymentRequestService._ensure_positive_amount(adoption_fee_cents)
        safe_title = str(title or "").strip() or "Adoption payment"
        safe_instructions = str(instructions or "").strip()
        safe_currency = str(currency or "usd").strip().lower() or "usd"
        woofer_fee_cents = ApplicationPaymentRequestService.calculate_woofer_fee_cents(
            safe_amount
        )
        payment_request = ApplicationPaymentRequest.objects.create(
            application=application,
            title=safe_title,
            instructions=safe_instructions,
            requested_by_label=application.organization.name or "Organization",
            adoption_fee_cents=safe_amount,
            woofer_fee_cents=woofer_fee_cents,
            total_cents=safe_amount + woofer_fee_cents,
            currency=safe_currency,
            metadata={},
        )
        ApplicationHubService.create_system_message(
            application=application,
            kind=ApplicationMessage.Kind.PAYMENT_UPDATE,
            body=(
                f"{application.organization.name or 'The organization'} requested a payment through Woofer. "
                f"The adoption amount is {safe_amount / 100:.2f} {safe_currency.upper()}, "
                f"and Woofer's service fee adds {woofer_fee_cents / 100:.2f} {safe_currency.upper()}."
            ),
            metadata={
                "payment_request_id": str(payment_request.payment_request_id),
                "total_cents": payment_request.total_cents,
            },
        )
        return payment_request

    @staticmethod
    def get_for_user(*, user, payment_request_id) -> ApplicationPaymentRequest:
        try:
            return ApplicationPaymentRequest.objects.select_related(
                "application",
                "application__organization",
                "application__pet",
                "application__user",
            ).get(
                payment_request_id=payment_request_id,
                application__user=user,
            )
        except ApplicationPaymentRequest.DoesNotExist as exc:
            raise NotFound("Payment request not found.") from exc

    @staticmethod
    def create_checkout_for_user(
        *,
        user,
        payment_request_id,
        success_url: str,
        cancel_url: str,
    ) -> dict:
        payment_request = ApplicationPaymentRequestService.get_for_user(
            user=user,
            payment_request_id=payment_request_id,
        )
        if payment_request.status == ApplicationPaymentRequest.Status.PAID:
            raise ValidationError({"payment": ["This Woofer payment request is already complete."]})

        organization = payment_request.application.organization
        OrganizationConnectService.assert_payment_ready(organization)

        connected_account_id = str(
            organization.stripe_connected_account_id or ""
        ).strip()
        if not connected_account_id:
            raise ValidationError(
                {
                    "payment": [
                        "This organization is not ready to collect adoption payments through Woofer yet."
                    ]
                }
            )

        metadata = {
            "payment_type": "APPLICATION_PAYMENT",
            "payment_request_id": str(payment_request.payment_request_id),
            "application_id": str(payment_request.application_id),
            "organization_id": str(payment_request.application.organization_id),
        }
        description_bits = [
            f"Adoption fee for {payment_request.application.pet.name}",
            f"Woofer service fee included: {payment_request.woofer_fee_cents / 100:.2f} {payment_request.currency.upper()}",
        ]
        if payment_request.instructions:
            description_bits.append(payment_request.instructions)

        try:
            session = ApplicationPaymentRequestService._stripe_client().v1.checkout.sessions.create(
                {
                    "mode": "payment",
                    "success_url": success_url,
                    "cancel_url": cancel_url,
                    "billing_address_collection": "auto",
                    "client_reference_id": str(user.id),
                    "customer_email": getattr(user, "email", "") or None,
                    "line_items": [
                        {
                            "quantity": 1,
                            "price_data": {
                                "currency": payment_request.currency,
                                "unit_amount": payment_request.total_cents,
                                "product_data": {
                                    "name": payment_request.title,
                                    "description": " ".join(description_bits),
                                },
                            },
                        }
                    ],
                    "metadata": metadata,
                    "payment_intent_data": {
                        "metadata": metadata,
                        "application_fee_amount": payment_request.woofer_fee_cents,
                        "transfer_data": {
                            "destination": connected_account_id,
                        },
                    },
                }
            )
        except Exception as exc:
            payment_request.status = ApplicationPaymentRequest.Status.FAILED
            payment_request.metadata = {
                **(payment_request.metadata or {}),
                "error": exc.__class__.__name__,
            }
            payment_request.save(update_fields=["status", "metadata", "updated_at"])
            raise ValidationError(
                {"payment": ["Woofer could not start that payment checkout right now."]}
            ) from exc

        payment_request.stripe_checkout_session_id = str(getattr(session, "id", "") or "")
        payment_request.checkout_url = str(getattr(session, "url", "") or "")
        payment_request.save(
            update_fields=[
                "stripe_checkout_session_id",
                "checkout_url",
                "updated_at",
            ]
        )
        return {
            "payment_request_id": str(payment_request.payment_request_id),
            "checkout_session_id": payment_request.stripe_checkout_session_id,
            "checkout_url": payment_request.checkout_url,
        }

    @staticmethod
    def _find_for_session(session) -> ApplicationPaymentRequest | None:
        session_id = str(getattr(session, "id", "") or "").strip()
        if session_id:
            request = (
                ApplicationPaymentRequest.objects.select_related(
                    "application",
                    "application__organization",
                    "application__pet",
                )
                .filter(stripe_checkout_session_id=session_id)
                .order_by("-created_at")
                .first()
            )
            if request is not None:
                return request

        metadata = getattr(session, "metadata", {}) or {}
        payment_request_id = str(metadata.get("payment_request_id") or "").strip()
        if payment_request_id:
            return ApplicationPaymentRequest.objects.select_related(
                "application",
                "application__organization",
                "application__pet",
            ).filter(payment_request_id=payment_request_id).first()
        return None

    @staticmethod
    def _apply_checkout_session(payment_request: ApplicationPaymentRequest, session, *, event_type: str = "") -> ApplicationPaymentRequest:
        stripe_status = str(getattr(session, "status", "") or "").lower()
        stripe_payment_status = str(getattr(session, "payment_status", "") or "").lower()
        payment_intent = getattr(session, "payment_intent", "")
        was_paid = payment_request.status == ApplicationPaymentRequest.Status.PAID

        if event_type == "checkout.session.async_payment_failed":
            payment_request.status = ApplicationPaymentRequest.Status.FAILED
        elif stripe_payment_status == "paid":
            payment_request.status = ApplicationPaymentRequest.Status.PAID
            payment_request.paid_at = payment_request.paid_at or timezone.now()
        elif stripe_status == "expired":
            payment_request.status = ApplicationPaymentRequest.Status.EXPIRED
        else:
            payment_request.status = ApplicationPaymentRequest.Status.OPEN

        payment_request.stripe_checkout_session_id = str(getattr(session, "id", "") or "")
        payment_request.stripe_payment_intent_id = str(payment_intent or "")
        payment_request.save(
            update_fields=[
                "status",
                "paid_at",
                "stripe_checkout_session_id",
                "stripe_payment_intent_id",
                "updated_at",
            ]
        )

        if payment_request.status == ApplicationPaymentRequest.Status.PAID and not was_paid:
            ApplicationHubService.create_system_message(
                application=payment_request.application,
                kind=ApplicationMessage.Kind.PAYMENT_UPDATE,
                body=(
                    f"Woofer confirmed payment for {payment_request.application.pet.name}. "
                    "The organization can now continue the final adoption steps here."
                ),
                metadata={"payment_request_id": str(payment_request.payment_request_id)},
            )

        return payment_request

    @staticmethod
    def confirm_checkout_session(*, session_id: str) -> ApplicationPaymentRequest:
        safe_session_id = str(session_id or "").strip()
        if not safe_session_id:
            raise ValidationError({"session_id": ["Stripe session id is required."]})

        try:
            session = ApplicationPaymentRequestService._stripe_client().v1.checkout.sessions.retrieve(
                safe_session_id
            )
        except Exception as exc:
            raise ValidationError({"payment": ["Woofer could not verify that Stripe session."]}) from exc

        payment_request = ApplicationPaymentRequestService._find_for_session(session)
        if payment_request is None:
            raise ValidationError({"payment": ["That Woofer payment request could not be found."]})

        return ApplicationPaymentRequestService._apply_checkout_session(payment_request, session)

    @staticmethod
    def sync_checkout_session(session, *, event_type: str = "") -> ApplicationPaymentRequest | None:
        payment_request = ApplicationPaymentRequestService._find_for_session(session)
        if payment_request is None:
            return None
        return ApplicationPaymentRequestService._apply_checkout_session(
            payment_request,
            session,
            event_type=event_type,
        )
