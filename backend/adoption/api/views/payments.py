from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from adoption.api.serializers.payments import (
    CheckoutConfirmSerializer,
    DonationCheckoutSerializer,
    FullVerificationCheckoutSerializer,
)
from adoption.services.payment_plan_service import PaymentPlanService
from adoption.services.user_profile_service import UserProfileService
from adoption.services.woofer_payment_service import WooferPaymentService


class PaymentPlanCatalogView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response(PaymentPlanService.catalog())


class FullVerificationCheckoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = FullVerificationCheckoutSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        profile = UserProfileService.get_or_create_profile(request.user)
        result = WooferPaymentService.create_full_verification_checkout(
            profile=profile,
            success_url=serializer.validated_data["success_url"],
            cancel_url=serializer.validated_data["cancel_url"],
        )
        return Response(result)


class DonationCheckoutView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = DonationCheckoutSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)

        profile = None
        if getattr(request, "user", None) and getattr(request.user, "is_authenticated", False):
            profile = UserProfileService.get_or_create_profile(request.user)

        result = WooferPaymentService.create_donation_checkout(
            amount_cents=serializer.validated_data["amount_cents"],
            success_url=serializer.validated_data["success_url"],
            cancel_url=serializer.validated_data["cancel_url"],
            profile=profile,
            customer_email=getattr(getattr(request, "user", None), "email", "") or "",
        )
        return Response(result)


class CheckoutConfirmView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = CheckoutConfirmSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        payment = WooferPaymentService.confirm_checkout_session(
            session_id=serializer.validated_data["session_id"]
        )
        return Response(
            {
                "payment_id": str(payment.payment_id),
                "kind": payment.kind,
                "status": payment.status,
                "amount_cents": payment.amount_cents,
                "currency": payment.currency,
            }
        )
