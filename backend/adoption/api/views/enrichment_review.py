from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from adoption.services.enrichment_review_service import (
    EnrichmentReviewNotFoundError,
    EnrichmentReviewService,
    EnrichmentReviewValidationError,
)


class EnrichmentReviewView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        asset_type = (request.query_params.get("asset_type") or "").strip() or None
        review_status = (request.query_params.get("review_status") or "").strip() or None
        generation_status = (request.query_params.get("generation_status") or "").strip() or None
        stale_only = str(request.query_params.get("stale_only") or "").strip().lower() in {
            "1",
            "true",
            "yes",
            "on",
        }

        limit = 25
        limit_raw = request.query_params.get("limit")
        if limit_raw:
            try:
                limit = max(1, min(int(limit_raw), 100))
            except (TypeError, ValueError):
                limit = 25

        try:
            payload = EnrichmentReviewService.build_dashboard(
                asset_type=asset_type,
                review_status=review_status,
                generation_status=generation_status,
                stale_only=stale_only,
                limit=limit,
            )
        except EnrichmentReviewValidationError as exc:
            raise ValidationError(str(exc)) from exc

        return Response(payload)


class EnrichmentReviewActionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, asset_type: str, pet_id: str, action: str):
        try:
            item = EnrichmentReviewService.review_asset(
                pet_id=str(pet_id),
                asset_type=asset_type,
                action=action,
            )
        except EnrichmentReviewValidationError as exc:
            raise ValidationError(str(exc)) from exc
        except EnrichmentReviewNotFoundError as exc:
            raise NotFound(str(exc)) from exc

        return Response(
            {
                "item": item,
                "message": (
                    "Enrichment approved."
                    if str(action).strip().lower() == "approve"
                    else "Enrichment rejected."
                ),
            }
        )
