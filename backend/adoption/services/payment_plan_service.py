from __future__ import annotations

from django.conf import settings


class PaymentPlanService:
    @staticmethod
    def stripe_enabled() -> bool:
        return bool(getattr(settings, "STRIPE_SECRET_KEY", ""))

    @staticmethod
    def _format_amount(amount_cents: int, currency: str) -> str:
        normalized_currency = str(currency or "usd").upper()
        amount = max(int(amount_cents or 0), 0) / 100
        return f"{normalized_currency} ${amount:,.2f}"

    @staticmethod
    def full_verification_plan() -> dict:
        amount_cents = max(int(getattr(settings, "WOOFER_FULL_VERIFICATION_PRICE_CENTS", 0) or 0), 0)
        currency = str(getattr(settings, "WOOFER_PAYMENT_CURRENCY", "usd") or "usd").lower()
        stripe_price_id = str(getattr(settings, "STRIPE_FULL_VERIFICATION_PRICE_ID", "") or "").strip()
        return {
            "code": "full_verification",
            "name": "Woofer Verified",
            "description": (
                "Unlock Stripe Identity, raise your Woofer application limit, add a Woofer Verified badge, and send stronger trust signals to rescues. This is not a background check."
            ),
            "amount_cents": amount_cents,
            "currency": currency,
            "stripe_price_id": stripe_price_id,
            "price_display": PaymentPlanService._format_amount(amount_cents, currency),
            "enabled": PaymentPlanService.stripe_enabled() and amount_cents > 0,
        }

    @staticmethod
    def donation_plans() -> list[dict]:
        currency = str(getattr(settings, "WOOFER_PAYMENT_CURRENCY", "usd") or "usd").lower()
        amounts = getattr(settings, "WOOFER_DONATION_AMOUNTS", []) or []
        stripe_price_ids = getattr(settings, "STRIPE_DONATION_PRICE_IDS", {}) or {}
        payment_links = getattr(settings, "STRIPE_DONATION_PAYMENT_LINKS", {}) or {}
        items = []
        for amount_cents in amounts:
            safe_amount = max(int(amount_cents or 0), 0)
            if safe_amount <= 0:
                continue
            items.append(
                {
                    "code": f"donation_{safe_amount}",
                    "name": "Support Woofer",
                    "description": "Help cover the trust, review, and rescue handoff work behind the app.",
                    "amount_cents": safe_amount,
                    "currency": currency,
                    "stripe_price_id": str(stripe_price_ids.get(safe_amount) or "").strip(),
                    "payment_link_url": str(payment_links.get(safe_amount) or "").strip(),
                    "price_display": PaymentPlanService._format_amount(safe_amount, currency),
                    "enabled": PaymentPlanService.stripe_enabled(),
                }
            )
        return items

    @staticmethod
    def donation_plan_for_amount(amount_cents: int) -> dict | None:
        safe_amount = max(int(amount_cents or 0), 0)
        for item in PaymentPlanService.donation_plans():
            if int(item.get("amount_cents") or 0) == safe_amount:
                return item
        return None

    @staticmethod
    def catalog() -> dict:
        return {
            "stripe_enabled": PaymentPlanService.stripe_enabled(),
            "full_verification": PaymentPlanService.full_verification_plan(),
            "donations": PaymentPlanService.donation_plans(),
        }
