from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from adoption.api.serializers.profile import AdopterProfileSerializer
from adoption.api.serializers.profile_verification import (
    IdentityVerificationConfirmSerializer,
    IdentityVerificationStartSerializer,
    VerificationAssetUploadSerializer,
)
from adoption.services.stripe_identity_service import StripeIdentityService
from adoption.services.user_profile_service import UserProfileService
from adoption.services.user_verification_service import UserVerificationService


class ProfileVerificationAssetUploadView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        serializer = VerificationAssetUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        UserVerificationService.upload_asset(
            request.user,
            kind=serializer.validated_data["kind"],
            uploaded_file=serializer.validated_data["file"],
        )
        profile = UserProfileService.get_or_create_profile(request.user)
        return Response(AdopterProfileSerializer(profile).data)


class ProfileVerificationAssetDeleteView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, asset_id):
        profile = UserVerificationService.delete_asset(request.user, asset_id=asset_id)
        return Response(AdopterProfileSerializer(profile).data)


class ProfileIdentityVerificationSubmitView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        profile = UserVerificationService.submit_identity_verification(request.user)
        return Response(AdopterProfileSerializer(profile).data)


class ProfileIdentityVerificationStartView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = IdentityVerificationStartSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        return Response(
            StripeIdentityService.create_identity_verification_session(
                user=request.user,
                return_url=serializer.validated_data["return_url"],
            )
        )


class ProfileIdentityVerificationConfirmView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = IdentityVerificationConfirmSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        profile = StripeIdentityService.confirm_identity_verification(
            user=request.user,
            session_id=serializer.validated_data.get("session_id", ""),
        )
        return Response(AdopterProfileSerializer(profile).data)


class ProfileFullVerificationSubmitView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        profile = UserVerificationService.submit_full_verification(request.user)
        return Response(AdopterProfileSerializer(profile).data)
