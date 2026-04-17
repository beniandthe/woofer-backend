from rest_framework import serializers
from adoption.models import AdopterProfile
from adoption.profile_preferences import normalize_profile_preferences
from adoption.services.user_verification_service import UserVerificationService

class AdopterProfileSerializer(serializers.ModelSerializer):
    user_id = serializers.CharField(read_only=True)
    last_home_visit_at = serializers.DateTimeField(read_only=True)
    verification_assets = serializers.SerializerMethodField()
    can_apply = serializers.SerializerMethodField()

    class Meta:
        model = AdopterProfile
        fields = [
            "user_id",
            "home_type",
            "housing_status",
            "has_kids",
            "has_dogs",
            "has_cats",
            "phone_number",
            "address_line_1",
            "address_line_2",
            "city",
            "state_region",
            "work_schedule",
            "activity_level",
            "experience_level",
            "notify_new_matches",
            "notify_application_updates",
            "notify_liked_pet_updates",
            "notify_woofer_tips",
            "default_feed_mode",
            "play_landing_intro",
            "reduced_motion",
            "id_verification_status",
            "housing_verification_status",
            "verification_access_status",
            "verification_payment_status",
            "verification_beta_requested_at",
            "verification_assets",
            "can_apply",
            "preferences",
            "home_postal_code",
            "last_home_visit_at",
        ]
        read_only_fields = [
            "id_verification_status",
            "housing_verification_status",
            "verification_access_status",
            "verification_payment_status",
            "verification_beta_requested_at",
        ]

    def validate_home_postal_code(self, value):
        return (value or "").strip()

    def validate_phone_number(self, value):
        return (value or "").strip()

    def validate_address_line_1(self, value):
        return (value or "").strip()

    def validate_address_line_2(self, value):
        return (value or "").strip()

    def validate_city(self, value):
        return (value or "").strip()

    def validate_state_region(self, value):
        return (value or "").strip()

    def validate_preferences(self, value):
        return normalize_profile_preferences(value)

    def get_verification_assets(self, obj):
        return UserVerificationService.build_asset_summary(obj)

    def get_can_apply(self, obj):
        return obj.id_verification_status == AdopterProfile.VerificationStatus.VERIFIED
