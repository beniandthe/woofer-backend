from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from adoption.services.listing_review_service import ListingReviewService


class ListingReviewView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        source = (request.query_params.get("source") or "").strip() or None
        publish_state = (request.query_params.get("publish_state") or "").strip() or None
        listing_kind = (request.query_params.get("listing_kind") or "").strip() or None

        limit = 25
        limit_raw = request.query_params.get("limit")
        if limit_raw:
            try:
                limit = max(1, min(int(limit_raw), 100))
            except (TypeError, ValueError):
                limit = 25

        return Response(
            ListingReviewService.build_dashboard(
                source=source,
                publish_state=publish_state,
                listing_kind=listing_kind,
                limit=limit,
            )
        )
