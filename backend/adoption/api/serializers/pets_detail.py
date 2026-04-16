from rest_framework import serializers
from adoption.models import Pet
from adoption.services.application_process_service import ApplicationProcessService
from adoption.services.pet_ai_enrichment_public_service import PetAIEnrichmentPublicService
from adoption.services.pet_detail_presentation_service import PetDetailPresentationService
from adoption.services.ranking_service import RankingService

class PetDetailSerializer(serializers.ModelSerializer):
    pet_id = serializers.UUIDField(read_only=True)
    organization = serializers.SerializerMethodField()
    why_shown = serializers.SerializerMethodField()
    apply_url = serializers.CharField(read_only=True)
    apply_hint = serializers.CharField(read_only=True)
    adoption = serializers.SerializerMethodField()
    display = serializers.SerializerMethodField()
    ai_enrichment = serializers.SerializerMethodField()

    class Meta:
        model = Pet
        fields = [
            "pet_id",
            "source",
            "external_id",
            "name",
            "species",
            "age_group",
            "size",
            "sex",
            "breed_primary",
            "breed_secondary",
            "is_mixed",
            "photos",
            "raw_description",
            "ai_description",
            "ai_enrichment",
            "temperament_tags",
            "special_needs_flags",
            "listed_at",
            "last_seen_at",
            "status",
            "why_shown",
            "organization",
            "apply_url",
            "apply_hint",
            "adoption",
            "display",
        ]

    def get_organization(self, obj):
        org = obj.organization
        return {
            "organization_id": org.organization_id,
            "source": org.source,
            "source_org_id": org.source_org_id,
            "name": org.name,
            "contact_email": org.contact_email,
            "location": org.location,
            "is_active": org.is_active,
        }

    def get_why_shown(self, obj):
        return RankingService.reasons_for_pet(obj)

    def get_adoption(self, obj):
        return ApplicationProcessService.build_for_pet(obj)

    def get_display(self, obj):
        return PetDetailPresentationService.build_for_pet(obj)

    def get_ai_enrichment(self, obj):
        return PetAIEnrichmentPublicService.build_for_pet(obj)
