from rest_framework import serializers
from adoption.models import Interest
from adoption.services.feed_card_presentation_service import FeedCardPresentationService
from adoption.services.media_hygiene_service import MediaHygieneService

class InterestsListItemSerializer(serializers.ModelSerializer):
    interest_id = serializers.UUIDField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)

    pet = serializers.SerializerMethodField()

    class Meta:
        model = Interest
        fields = ["interest_id", "created_at", "pet"]

    def get_pet(self, obj):
        pet = obj.pet
        org = pet.organization
        return {
            "pet_id": str(pet.pet_id),
            "name": pet.name,
            "age_group": pet.age_group,
            "size": pet.size,
            "photos": MediaHygieneService.clean_photo_urls(pet.photos),
            "ai_description": pet.ai_description,
            "display": FeedCardPresentationService.build_for_pet(pet),
            "temperament_tags": pet.temperament_tags,
            "organization": {
                "organization_id": str(org.organization_id),
                "name": org.name,
                "location": org.location,
            },
        }
