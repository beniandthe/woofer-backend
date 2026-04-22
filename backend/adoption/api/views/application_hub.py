from __future__ import annotations

from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from adoption.api.serializers.application_hub import (
    ApplicationHubDetailSerializer,
    ApplicationMessageRequestSerializer,
    ApplicationPaymentCheckoutSerializer,
    ApplicationPaymentConfirmSerializer,
    ApplicationPaymentRequestCreateSerializer,
    ApplicationReviewStatusRequestSerializer,
    OrganizationApplicationHubSerializer,
)
from adoption.services.application_hub_service import ApplicationHubService
from adoption.services.application_payment_request_service import (
    ApplicationPaymentRequestService,
)
from adoption.services.organization_connect_service import OrganizationConnectService


class ApplicationDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, application_id):
        application = ApplicationHubService.get_user_application(
            user=request.user,
            application_id=application_id,
        )
        return Response(ApplicationHubDetailSerializer(application).data)


class ApplicationMessageCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, application_id):
        serializer = ApplicationMessageRequestSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        ApplicationHubService.create_adopter_message(
            user=request.user,
            application_id=application_id,
            body=serializer.validated_data["body"],
        )
        application = ApplicationHubService.get_user_application(
            user=request.user,
            application_id=application_id,
        )
        return Response(ApplicationHubDetailSerializer(application).data)


class ApplicationPaymentRequestCheckoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, payment_request_id):
        serializer = ApplicationPaymentCheckoutSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        result = ApplicationPaymentRequestService.create_checkout_for_user(
            user=request.user,
            payment_request_id=payment_request_id,
            success_url=serializer.validated_data["success_url"],
            cancel_url=serializer.validated_data["cancel_url"],
        )
        return Response(result)


class ApplicationPaymentConfirmView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ApplicationPaymentConfirmSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        payment_request = ApplicationPaymentRequestService.confirm_checkout_session(
            session_id=serializer.validated_data["session_id"]
        )
        return Response(
            {
                "payment_request_id": str(payment_request.payment_request_id),
                "status": payment_request.status,
                "total_cents": payment_request.total_cents,
                "currency": payment_request.currency,
            }
        )


class OrganizationApplicationHubView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, application_id, token):
        application = ApplicationHubService.get_org_application(
            application_id=application_id,
            token=token,
        )
        return Response(OrganizationApplicationHubSerializer(application).data)


class OrganizationApplicationMessageCreateView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request, application_id, token):
        serializer = ApplicationMessageRequestSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        ApplicationHubService.create_organization_message(
            application_id=application_id,
            token=token,
            body=serializer.validated_data["body"],
        )
        application = ApplicationHubService.get_org_application(
            application_id=application_id,
            token=token,
        )
        return Response(OrganizationApplicationHubSerializer(application).data)


class OrganizationApplicationReviewUpdateView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request, application_id, token):
        serializer = ApplicationReviewStatusRequestSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        application = ApplicationHubService.set_review_status_for_org(
            application_id=application_id,
            token=token,
            status=serializer.validated_data["status"],
        )
        return Response(OrganizationApplicationHubSerializer(application).data)


class OrganizationApplicationPaymentRequestCreateView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request, application_id, token):
        serializer = ApplicationPaymentRequestCreateSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        ApplicationPaymentRequestService.create_for_org(
            application_id=application_id,
            token=token,
            adoption_fee_cents=serializer.validated_data["adoption_fee_cents"],
            instructions=serializer.validated_data.get("instructions", ""),
            title=serializer.validated_data.get("title", ""),
            currency=serializer.validated_data.get("currency", "usd"),
        )
        application = ApplicationHubService.get_org_application(
            application_id=application_id,
            token=token,
        )
        return Response(OrganizationApplicationHubSerializer(application).data)


class OrganizationConnectOnboardingView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request, application_id, token):
        result = OrganizationConnectService.create_onboarding_link_for_org(
            application_id=application_id,
            token=token,
        )
        return Response(result)


class OrganizationConnectSyncView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request, application_id, token):
        organization = OrganizationConnectService.sync_for_org(
            application_id=application_id,
            token=token,
        )
        return Response(OrganizationConnectService.build_portal_state(organization))
