from rest_framework import serializers
from adoption.models import Pet
from adoption.services.feed_card_presentation_service import FeedCardPresentationService
from adoption.services.media_hygiene_service import MediaHygieneService
from adoption.services.pet_ai_enrichment_public_service import PetAIEnrichmentPublicService
from adoption.services.pet_photo_intelligence_public_service import PetPhotoIntelligencePublicService
from adoption.services.ranking_service import RankingService


class PetFeedItemSerializer(serializers.ModelSerializer):
    pet_id = serializers.UUIDField(read_only=True)
    photos = serializers.SerializerMethodField()
    organization = serializers.SerializerMethodField()
    why_shown = serializers.SerializerMethodField()
    is_interested = serializers.SerializerMethodField()
    interest_status = serializers.SerializerMethodField()
    apply_url = serializers.CharField(read_only=True)
    apply_hint = serializers.CharField(read_only=True)
    display = serializers.SerializerMethodField()
    ai_enrichment = serializers.SerializerMethodField()
    
    
    class Meta:
        model = Pet
        fields = [
            "pet_id",
            "name",
            "species",
            "age_group",
            "size",
            "photos",
            "ai_description",
            "ai_enrichment",
            "display",
            "temperament_tags",
            "organization",
            "why_shown",
            "is_interested",
            "interest_status",
            "apply_url",
            "apply_hint",
        ]

    def get_photos(self, obj):
        return PetPhotoIntelligencePublicService.ordered_photos_for_pet(obj)

    def get_display(self, obj):
        return FeedCardPresentationService.build_for_pet(obj)

    def get_ai_enrichment(self, obj):
        return PetAIEnrichmentPublicService.build_for_pet(obj)

    
    def get_organization(self, obj):
        org = obj.organization
        return {
            "organization_id": org.organization_id,
            "name": org.name,
            "location": org.location,
        }

    def get_why_shown(self, obj):
        return RankingService.reasons_for_pet(obj)

    def get_is_interested(self, obj):
        interest_map = self.context.get("interest_map", {})
        return str(obj.pet_id) in interest_map

    def get_interest_status(self, obj):
        interest_map = self.context.get("interest_map", {})
        return interest_map.get(str(obj.pet_id))  
