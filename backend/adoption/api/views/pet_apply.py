from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from adoption.services.application_service import ApplicationService
from adoption.api.serializers.application import (
    ApplicationCreateRequestSerializer,
    ApplicationCreateResponseSerializer,
)


class PetApplyCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pet_id: str):
        request_serializer = ApplicationCreateRequestSerializer(data=request.data or {})
        request_serializer.is_valid(raise_exception=True)
        payload = request_serializer.validated_data.get("payload") or {}
        organization_id = request_serializer.validated_data.get("organization_id")
        
        app = ApplicationService.create_application(
            user=request.user,
            pet_id=str(pet_id),
            payload=payload,
            organization_id=organization_id,
        )

        return Response(ApplicationCreateResponseSerializer(app).data)
