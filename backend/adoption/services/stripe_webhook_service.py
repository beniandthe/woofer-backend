from __future__ import annotations

from typing import Any

from django.conf import settings
from rest_framework.exceptions import ValidationError
import stripe

from adoption.services.stripe_identity_service import StripeIdentityService
from adoption.services.application_payment_request_service import (
    ApplicationPaymentRequestService,
)
from adoption.services.woofer_payment_service import WooferPaymentService


class StripeWebhookService:
    @staticmethod
    def _value(source: Any, key: str, default=None):
        if isinstance(source, dict):
            return source.get(key, default)
        return getattr(source, key, default)

    @staticmethod
    def _webhook_secret() -> str:
        return str(getattr(settings, "STRIPE_WEBHOOK_SECRET", "") or "").strip()

    @staticmethod
    def construct_event(*, payload: bytes, signature: str):
        secret = StripeWebhookService._webhook_secret()
        if not secret:
            raise ValidationError({"webhook": ["Stripe webhook secret is not configured."]})
        if not signature:
            raise ValidationError({"webhook": ["Stripe-Signature header is required."]})

        try:
            return stripe.Webhook.construct_event(payload, signature, secret)
        except stripe.SignatureVerificationError as exc:
            raise ValidationError({"webhook": ["Stripe webhook signature did not verify."]}) from exc
        except ValueError as exc:
            raise ValidationError({"webhook": ["Stripe webhook payload could not be parsed."]}) from exc

    @staticmethod
    def handle_event(event) -> dict:
        event_type = str(StripeWebhookService._value(event, "type", "") or "").strip()
        data = StripeWebhookService._value(event, "data", {}) or {}
        payload = StripeWebhookService._value(data, "object", {}) or {}

        handled = False
        if event_type.startswith("identity.verification_session."):
            StripeIdentityService.sync_webhook_session(payload)
            handled = event_type in {
                "identity.verification_session.processing",
                "identity.verification_session.verified",
                "identity.verification_session.requires_input",
                "identity.verification_session.canceled",
                "identity.verification_session.redacted",
            }
        elif event_type in {
            "checkout.session.completed",
            "checkout.session.async_payment_succeeded",
            "checkout.session.async_payment_failed",
            "checkout.session.expired",
        }:
            WooferPaymentService.sync_checkout_session(payload, event_type=event_type)
            ApplicationPaymentRequestService.sync_checkout_session(
                payload,
                event_type=event_type,
            )
            handled = True

        return {
            "event_type": event_type,
            "handled": handled,
        }
