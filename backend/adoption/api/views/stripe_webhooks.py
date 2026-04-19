from __future__ import annotations

from django.http import HttpResponse
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from adoption.services.stripe_webhook_service import StripeWebhookService


@method_decorator(csrf_exempt, name="dispatch")
class StripeWebhookView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        signature = request.headers.get("Stripe-Signature", "")
        event = StripeWebhookService.construct_event(
            payload=request.body,
            signature=signature,
        )
        StripeWebhookService.handle_event(event)
        return HttpResponse(status=200)
