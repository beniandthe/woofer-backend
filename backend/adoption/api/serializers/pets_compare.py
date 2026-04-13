from rest_framework import serializers

from adoption.models import Pet
from adoption.services.feed_card_presentation_service import FeedCardPresentationService
from adoption.services.media_hygiene_service import MediaHygieneService
from adoption.services.ranking_service import RankingService


class PetCompareItemSerializer(serializers.ModelSerializer):
    pet_id = serializers.UUIDField(read_only=True)
    organization = serializers.SerializerMethodField()
    why_shown = serializers.SerializerMethodField()
    apply_hint = serializers.CharField(read_only=True)
    photos = serializers.SerializerMethodField()
    display = serializers.SerializerMethodField()

    class Meta:
        model = Pet
        fields = [
            "pet_id",
            "name",
            "species",
            "age_group",
            "size",
            "sex",
            "breed_primary",
            "breed_secondary",
            "is_mixed",
            "photos",
            "ai_description",
            "display",
            "temperament_tags",
            "special_needs_flags",
            "why_shown",
            "organization",
            "apply_hint",
        ]

    def get_photos(self, obj):
        return MediaHygieneService.clean_photo_urls(getattr(obj, "photos", []) or [])

    def get_display(self, obj):
        return FeedCardPresentationService.build_for_pet(obj)

    def get_organization(self, obj):
        org = obj.organization
        return {
            "organization_id": org.organization_id,
            "name": org.name,
            "location": org.location,
        }

    def get_why_shown(self, obj):
        return RankingService.reasons_for_pet(obj)
