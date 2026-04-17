from rest_framework import serializers
from adoption.models import Application
from adoption.services.application_process_service import ApplicationProcessService
from adoption.services.application_journey_service import ApplicationJourneyService
from adoption.services.feed_card_presentation_service import FeedCardPresentationService
from adoption.services.media_hygiene_service import MediaHygieneService


class ApplicationsListItemSerializer(serializers.ModelSerializer):
    application_id = serializers.UUIDField(read_only=True)
    pet_id = serializers.UUIDField(source="pet.pet_id", read_only=True)
    organization_id = serializers.UUIDField(source="organization.organization_id", read_only=True)
    pet_name = serializers.CharField(source="pet.name", read_only=True)
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    organization_location = serializers.CharField(source="organization.location", read_only=True)
    organization_contact_email = serializers.EmailField(source="organization.contact_email", read_only=True)
    email_status = serializers.CharField(read_only=True)
    apply_url = serializers.CharField(source="pet.apply_url", read_only=True)
    apply_hint = serializers.CharField(source="pet.apply_hint", read_only=True)

    pet = serializers.SerializerMethodField()
    handoff = serializers.SerializerMethodField()
    applicant_message = serializers.SerializerMethodField()
    adoption = serializers.SerializerMethodField()
    journey = serializers.SerializerMethodField()
    organization_review = serializers.SerializerMethodField()

    class Meta:
        model = Application
        fields = [
            "application_id",
            "pet_id",
            "pet_name",
            "organization_id",
            "organization_name",
            "organization_location",
            "organization_contact_email",
            "email_status",
            "created_at",
            "apply_url",
            "apply_hint",
            "applicant_message",
            "adoption",
            "pet",
            "handoff",
            "organization_review",
            "journey",
        ]

    def get_pet(self, obj):
        pet = obj.pet
        org = obj.organization
        # mini-card only (demo-grade)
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

    def get_handoff(self, obj):
        # Whitelist only the parts to expose in list views
        hp = obj.handoff_payload or {}

        disclaimer = hp.get("disclaimer") or {}
        pet = hp.get("pet") or {}

        return {
            "version": hp.get("version"),
            "type": hp.get("type"),
            "generated_at": hp.get("generated_at"),
            "disclaimer": {
                "application_is_not_approval": bool(disclaimer.get("application_is_not_approval", False)),
            },
            "apply_url_present": bool(pet.get("apply_url") or obj.pet.apply_url),
        }

    def get_applicant_message(self, obj):
        return (obj.payload or {}).get("message", "")

    def get_adoption(self, obj):
        return ApplicationProcessService.build_for_pet(obj.pet, organization=obj.organization)

    def get_journey(self, obj):
        return ApplicationJourneyService.build(obj)

    def get_organization_review(self, obj):
        return {
            "status": obj.organization_review_status,
            "label": obj.organization_review_status.replace("_", " ").title(),
            "reviewed_at": obj.organization_reviewed_at,
        }
