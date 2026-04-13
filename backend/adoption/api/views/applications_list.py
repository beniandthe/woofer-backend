from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from adoption.api.serializers.applications_list import ApplicationsListItemSerializer
from adoption.services.application_service import ApplicationService

class ApplicationsListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        apps = ApplicationService.list_applications(request.user)

        return Response({
            "items": ApplicationsListItemSerializer(apps, many=True).data
        })
