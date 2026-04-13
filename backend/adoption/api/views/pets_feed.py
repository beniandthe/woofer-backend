from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError
from adoption.api.serializers.pets_feed import PetFeedItemSerializer
from adoption.services.pet_feed_service import PetFeedService, VALID_FEED_MODES

class PetsFeedView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        cursor = request.query_params.get("cursor")
        limit_raw = request.query_params.get("limit")
        mode = request.query_params.get("mode")

        limit = None
        if limit_raw is not None:
            try:
                limit = int(limit_raw)
            except ValueError:
                limit = None  # ignore bad limit

        if not PetFeedService.is_valid_mode(mode):
            raise ValidationError({
                "mode": f"Unsupported mode. Allowed values: {', '.join(VALID_FEED_MODES)}."
            })

        normalized_mode = PetFeedService.normalize_mode(mode)
        items, next_cursor = PetFeedService.get_feed(request.user, cursor, limit, mode=normalized_mode)

        return Response({
            "mode": normalized_mode,
            "items": PetFeedItemSerializer(
                items,
                many=True,
                context={"interest_map": {}},
            ).data,
            "next_cursor": next_cursor,
        })
