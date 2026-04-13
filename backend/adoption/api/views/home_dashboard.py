from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from adoption.api.serializers.pets_feed import PetFeedItemSerializer
from adoption.services.home_dashboard_service import HomeDashboardService


class HomeDashboardView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        dashboard = HomeDashboardService.build(request.user)
        return Response(
            {
                "previous_visit_at": dashboard.previous_visit_at,
                "current_visit_at": dashboard.current_visit_at,
                "new_match_count": dashboard.new_match_count,
                "new_matches": PetFeedItemSerializer(
                    dashboard.new_matches,
                    many=True,
                    context={"interest_map": {}},
                ).data,
                "shortlist_count": dashboard.shortlist_count,
                "shortlist_preview": dashboard.shortlist_preview,
                "application_summary": dashboard.application_summary,
                "alerts": dashboard.alerts,
            }
        )
