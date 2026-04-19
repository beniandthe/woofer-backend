from __future__ import annotations

import requests
import stripe
from django.conf import settings
from rest_framework.exceptions import ValidationError


class StripeClientService:
    @staticmethod
    def build_client() -> stripe.StripeClient:
        api_key = str(getattr(settings, "STRIPE_SECRET_KEY", "") or "").strip()
        if not api_key:
            raise ValidationError(
                {"payment": ["Woofer payments are not configured yet."]}
            )

        session = requests.Session()
        session.trust_env = bool(
            getattr(settings, "WOOFER_STRIPE_USE_ENV_PROXY", False)
        )
        http_client = stripe.RequestsClient(session=session)

        return stripe.StripeClient(
            api_key,
            stripe_version=getattr(settings, "STRIPE_API_VERSION", None),
            max_network_retries=2,
            http_client=http_client,
        )
