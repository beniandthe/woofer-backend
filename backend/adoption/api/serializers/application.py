from rest_framework import serializers
from adoption.models import Application
from adoption.services.application_process_service import ApplicationProcessService
from adoption.services.application_journey_service import ApplicationJourneyService


class ApplicationCreateRequestSerializer(serializers.Serializer):
    organization_id = serializers.UUIDField(required=False, allow_null=True)
    message = serializers.CharField(required=False, allow_blank=True, max_length=1000)
    payload = serializers.DictField(required=False)

    def validate(self, attrs):
        payload = dict(attrs.get("payload") or {})
        message = (attrs.get("message") or payload.get("message") or "").strip()

        if len(message) > 1000:
            raise serializers.ValidationError({"message": ["Ensure this field has no more than 1000 characters."]})

        if message:
            payload["message"] = message
        else:
            payload.pop("message", None)

        attrs["message"] = message
        attrs["payload"] = payload
        return attrs


class ApplicationCreateResponseSerializer(serializers.ModelSerializer):
    application_id = serializers.UUIDField(read_only=True)
    pet_id = serializers.UUIDField(source="pet.pet_id", read_only=True)
    organization_id = serializers.UUIDField(source="organization.organization_id", read_only=True)
    organization_contact_email = serializers.EmailField(source="organization.contact_email", read_only=True)
    email_status = serializers.CharField(read_only=True)
    apply_url = serializers.CharField(source="pet.apply_url", read_only=True)
    apply_hint = serializers.CharField(source="pet.apply_hint", read_only=True)
    pet_name = serializers.CharField(source="pet.name", read_only=True)
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    organization_location = serializers.CharField(source="organization.location", read_only=True)
    applicant_message = serializers.SerializerMethodField()
    adoption = serializers.SerializerMethodField()
    journey = serializers.SerializerMethodField()
    organization_review = serializers.SerializerMethodField()

    def get_journey(self, obj):
        return ApplicationJourneyService.build(obj)

    def get_applicant_message(self, obj):
        return (obj.payload or {}).get("message", "")

    def get_adoption(self, obj):
        return ApplicationProcessService.build_for_pet(obj.pet, organization=obj.organization)

    def get_organization_review(self, obj):
        return {
            "status": obj.organization_review_status,
            "label": obj.organization_review_status.replace("_", " ").title(),
            "reviewed_at": obj.organization_reviewed_at,
        }


    class Meta:
        model = Application
        fields = [
            "application_id",
            "pet_id",
            "organization_id",
            "organization_name",
            "organization_location",
            "organization_contact_email",
            "email_status",
            "payload",
            "apply_url",
            "apply_hint",
            "pet_name",
            "applicant_message",
            "adoption",
            "organization_review",
            "journey",
            "created_at",
        ]
