from django.contrib.auth import authenticate, get_user_model, login
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import PermissionDenied

from adoption.api.serializers.me import MeSerializer
from adoption.api.serializers.org_auth import (
    OrgAuthLoginRequestSerializer,
    OrgAuthSignupRequestSerializer,
)
from adoption.services.organization_membership_service import OrganizationMembershipService


User = get_user_model()


def _org_user_payload(user):
    membership = OrganizationMembershipService.primary_membership_for_user(user)
    organization = membership.organization
    return {
        "user": MeSerializer(user).data,
        "organization": {
            "organization_id": str(organization.organization_id),
            "name": organization.name,
            "contact_email": organization.contact_email,
            "location": organization.location,
            "website_url": organization.adoption_url,
        },
        "membership": {
            "membership_id": str(membership.membership_id),
            "role": membership.role,
            "status": membership.status,
            "approval_note": membership.approval_note,
            "verified_at": membership.verified_at,
        },
        "workspace_redirect": "/org/app/",
    }


@method_decorator(csrf_exempt, name="dispatch")
class OrgAuthSignupView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = OrgAuthSignupRequestSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)

        membership = OrganizationMembershipService.signup_owner_account(
            first_name=serializer.validated_data["first_name"],
            last_name=serializer.validated_data["last_name"],
            email=serializer.validated_data["email"],
            password=serializer.validated_data["password"],
            organization_name=serializer.validated_data["organization_name"],
            website_url=serializer.validated_data.get("website_url", ""),
            location=serializer.validated_data.get("location", ""),
        )

        login(request._request, membership.user)
        get_token(request._request)

        return Response(
            {
                **_org_user_payload(membership.user),
                "created": True,
            },
            status=status.HTTP_201_CREATED,
        )


@method_decorator(csrf_exempt, name="dispatch")
class OrgAuthLoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = OrgAuthLoginRequestSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]
        password = serializer.validated_data["password"]

        user = authenticate(request=request._request, username=email, password=password)
        if user is None:
            raise serializers.ValidationError(
                {"credentials": "Email or password did not match a Woofer organization account."}
            )
        if not user.is_active:
            raise serializers.ValidationError({"credentials": "This account is not active right now."})

        try:
            OrganizationMembershipService.primary_membership_for_user(user)
        except PermissionDenied as exc:
            raise serializers.ValidationError(
                {"credentials": "This email does not have a Woofer organization workspace yet."}
            ) from exc

        login(request._request, user)
        get_token(request._request)

        return Response(
            {
                **_org_user_payload(user),
                "created": False,
            },
            status=status.HTTP_200_OK,
        )


class OrgDashboardView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        data = OrganizationMembershipService.build_dashboard_for_user(request.user)
        return Response(data)
