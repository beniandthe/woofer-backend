from rest_framework import serializers
from adoption.models import AdopterProfile
from adoption.profile_preferences import normalize_profile_preferences

class AdopterProfileSerializer(serializers.ModelSerializer):
    user_id = serializers.CharField(read_only=True)
    last_home_visit_at = serializers.DateTimeField(read_only=True)

    class Meta:
        model = AdopterProfile
        fields = [
            "user_id",
            "home_type",
            "housing_status",
            "has_kids",
            "has_dogs",
            "has_cats",
            "work_schedule",
            "activity_level",
            "experience_level",
            "preferences",
            "home_postal_code",
            "last_home_visit_at",
        ]

    def validate_home_postal_code(self, value):
        return (value or "").strip()

    def validate_preferences(self, value):
        return normalize_profile_preferences(value)
