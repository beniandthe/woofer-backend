from __future__ import annotations

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
import stripe

from adoption.models import AdopterProfile, WooferPayment
from adoption.services.payment_plan_service import PaymentPlanService
from adoption.services.stripe_client_service import StripeClientService


class WooferPaymentService:
    @staticmethod
    def _value(source, key: str, default=None):
        if isinstance(source, dict):
            return source.get(key, default)
        return getattr(source, key, default)

    @staticmethod
    def _stripe_client() -> stripe.StripeClient:
        return StripeClientService.build_client()

    @staticmethod
    def _common_metadata(*, payment: WooferPayment) -> dict[str, str]:
        return {
            "payment_id": str(payment.payment_id),
            "payment_kind": payment.kind,
            "profile_id": str(payment.profile_id or ""),
        }

    @staticmethod
    def create_full_verification_checkout(
        *,
        profile: AdopterProfile,
        success_url: str,
        cancel_url: str,
    ) -> dict:
        plan = PaymentPlanService.full_verification_plan()
        if not plan["enabled"]:
            raise ValidationError({"payment": ["Rescue-Ready Packet payments are not ready yet."]})
        if profile.verification_payment_status == AdopterProfile.VerificationPaymentStatus.PAID:
            raise ValidationError({"payment": ["The Rescue-Ready Packet is already unlocked on this account."]})

        payment = WooferPayment.objects.create(
            profile=profile,
            kind=WooferPayment.Kind.FULL_VERIFICATION,
            amount_cents=plan["amount_cents"],
            currency=plan["currency"],
            metadata={
                "plan_code": plan["code"],
                "plan_name": plan["name"],
            },
        )
        metadata = WooferPaymentService._common_metadata(payment=payment)
        user = profile.user

        try:
            line_items = [{"quantity": 1}]
            if plan.get("stripe_price_id"):
                line_items[0]["price"] = str(plan["stripe_price_id"])
            else:
                line_items[0]["price_data"] = {
                    "currency": plan["currency"],
                    "unit_amount": plan["amount_cents"],
                    "product_data": {
                        "name": "Woofer Rescue-Ready Packet",
                        "description": plan["description"],
                    },
                }
            session = WooferPaymentService._stripe_client().v1.checkout.sessions.create(
                {
                    "mode": "payment",
                    "success_url": success_url,
                    "cancel_url": cancel_url,
                    "billing_address_collection": "auto",
                    "client_reference_id": str(user.id),
                    "customer_email": getattr(user, "email", "") or None,
                    "line_items": line_items,
                    "metadata": metadata,
                    "payment_intent_data": {
                        "metadata": metadata,
                    },
                }
            )
        except Exception as exc:
            payment.status = WooferPayment.Status.FAILED
            payment.metadata = {
                **payment.metadata,
                "error": exc.__class__.__name__,
            }
            payment.save(update_fields=["status", "metadata", "updated_at"])
            raise ValidationError(
                {"payment": ["Woofer could not start Stripe Checkout right now."]}
            ) from exc

        payment.stripe_checkout_session_id = str(getattr(session, "id", "") or "")
        payment.checkout_url = str(getattr(session, "url", "") or "")
        payment.save(
            update_fields=[
                "stripe_checkout_session_id",
                "checkout_url",
                "updated_at",
            ]
        )

        return {
            "payment_id": str(payment.payment_id),
            "checkout_session_id": payment.stripe_checkout_session_id,
            "checkout_url": payment.checkout_url,
        }

    @staticmethod
    def create_donation_checkout(
        *,
        amount_cents: int,
        success_url: str,
        cancel_url: str,
        profile: AdopterProfile | None = None,
        customer_email: str = "",
    ) -> dict:
        allowed_amounts = {item["amount_cents"] for item in PaymentPlanService.donation_plans()}
        safe_amount = int(amount_cents or 0)
        if safe_amount not in allowed_amounts:
            raise ValidationError({"amount_cents": ["Choose one of Woofer's listed support amounts."]})
        donation_plan = PaymentPlanService.donation_plan_for_amount(safe_amount) or {}

        payment = WooferPayment.objects.create(
            profile=profile,
            kind=WooferPayment.Kind.DONATION,
            amount_cents=safe_amount,
            currency=str(getattr(settings, "WOOFER_PAYMENT_CURRENCY", "usd") or "usd").lower(),
            metadata={"plan_code": f"donation_{safe_amount}"},
        )
        metadata = WooferPaymentService._common_metadata(payment=payment)

        try:
            line_items = [{"quantity": 1}]
            if donation_plan.get("stripe_price_id"):
                line_items[0]["price"] = str(donation_plan["stripe_price_id"])
            else:
                line_items[0]["price_data"] = {
                    "currency": payment.currency,
                    "unit_amount": payment.amount_cents,
                    "product_data": {
                        "name": "Support Woofer",
                        "description": "A one-time contribution to help Woofer keep rescue handoffs thoughtful and lightweight.",
                    },
                }
            session = WooferPaymentService._stripe_client().v1.checkout.sessions.create(
                {
                    "mode": "payment",
                    "success_url": success_url,
                    "cancel_url": cancel_url,
                    "billing_address_collection": "auto",
                    "customer_email": customer_email or None,
                    "line_items": line_items,
                    "metadata": metadata,
                    "payment_intent_data": {
                        "metadata": metadata,
                    },
                }
            )
        except Exception as exc:
            payment.status = WooferPayment.Status.FAILED
            payment.metadata = {
                **payment.metadata,
                "error": exc.__class__.__name__,
            }
            payment.save(update_fields=["status", "metadata", "updated_at"])
            raise ValidationError(
                {"payment": ["Woofer could not start Stripe Checkout right now."]}
            ) from exc

        payment.stripe_checkout_session_id = str(getattr(session, "id", "") or "")
        payment.checkout_url = str(getattr(session, "url", "") or "")
        payment.save(
            update_fields=[
                "stripe_checkout_session_id",
                "checkout_url",
                "updated_at",
            ]
        )

        return {
            "payment_id": str(payment.payment_id),
            "checkout_session_id": payment.stripe_checkout_session_id,
            "checkout_url": payment.checkout_url,
        }

    @staticmethod
    def _find_payment_for_session(session) -> WooferPayment | None:
        safe_session_id = str(WooferPaymentService._value(session, "id", "") or "").strip()
        payment = (
            WooferPayment.objects.select_related("profile", "profile__user")
            .filter(stripe_checkout_session_id=safe_session_id)
            .order_by("-created_at")
            .first()
        )
        if payment is not None:
            return payment

        metadata = WooferPaymentService._value(session, "metadata", {}) or {}
        payment_id = str(WooferPaymentService._value(metadata, "payment_id", "") or "").strip()
        if payment_id:
            return WooferPayment.objects.select_related("profile", "profile__user").filter(
                payment_id=payment_id
            ).first()
        return None

    @staticmethod
    def _apply_checkout_session(payment: WooferPayment, session, *, event_type: str = "") -> WooferPayment:
        stripe_status = str(WooferPaymentService._value(session, "status", "") or "").lower()
        stripe_payment_status = str(
            WooferPaymentService._value(session, "payment_status", "") or ""
        ).lower()
        payment_intent = WooferPaymentService._value(session, "payment_intent")

        if event_type == "checkout.session.async_payment_failed":
            payment.status = WooferPayment.Status.FAILED
        elif stripe_payment_status == "paid":
            payment.status = WooferPayment.Status.PAID
            payment.paid_at = payment.paid_at or timezone.now()
        elif stripe_status == "expired":
            payment.status = WooferPayment.Status.EXPIRED
        elif stripe_status == "complete":
            payment.status = WooferPayment.Status.PENDING
        else:
            payment.status = WooferPayment.Status.CANCELED

        payment.stripe_checkout_session_id = str(
            WooferPaymentService._value(session, "id", "") or ""
        )
        payment.stripe_payment_intent_id = str(payment_intent or "")
        payment.save(
            update_fields=[
                "status",
                "paid_at",
                "stripe_checkout_session_id",
                "stripe_payment_intent_id",
                "updated_at",
            ]
        )

        if (
            payment.kind == WooferPayment.Kind.FULL_VERIFICATION
            and payment.profile_id
            and payment.status == WooferPayment.Status.PAID
        ):
            profile = payment.profile
            profile.verification_payment_status = AdopterProfile.VerificationPaymentStatus.PAID
            profile.verification_access_status = AdopterProfile.VerificationAccessStatus.ACTIVE
            profile.save(
                update_fields=[
                    "verification_payment_status",
                    "verification_access_status",
                    "updated_at",
                ]
            )

        return payment

    @staticmethod
    @transaction.atomic
    def confirm_checkout_session(*, session_id: str) -> WooferPayment:
        safe_session_id = str(session_id or "").strip()
        if not safe_session_id:
            raise ValidationError({"session_id": ["Stripe session id is required."]})

        try:
            session = WooferPaymentService._stripe_client().v1.checkout.sessions.retrieve(
                safe_session_id
            )
        except Exception as exc:
            raise ValidationError({"payment": ["Woofer could not verify that Stripe session."]}) from exc

        payment = WooferPaymentService._find_payment_for_session(session)
        if payment is None:
            raise ValidationError({"payment": ["That Woofer payment record could not be found."]})

        return WooferPaymentService._apply_checkout_session(payment, session)

    @staticmethod
    @transaction.atomic
    def sync_checkout_session(session, *, event_type: str = "") -> WooferPayment | None:
        payment = WooferPaymentService._find_payment_for_session(session)
        if payment is None:
            return None
        return WooferPaymentService._apply_checkout_session(
            payment,
            session,
            event_type=event_type,
        )
