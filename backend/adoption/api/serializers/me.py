from rest_framework import serializers
from accounts.models import User

class MeSerializer(serializers.ModelSerializer):
    user_id = serializers.CharField(source="id", read_only=True)
    created_at = serializers.DateTimeField(read_only=True)

    class Meta:
        model = User
        fields = ["user_id", "username", "email", "first_name", "last_name", "auth_provider_id", "is_active", "created_at"]
        read_only_fields = ["user_id", "username", "auth_provider_id", "is_active", "created_at"]

    def validate_first_name(self, value):
        cleaned = (value or "").strip()
        if not cleaned:
            raise serializers.ValidationError("First name is required.")
        return cleaned

    def validate_last_name(self, value):
        cleaned = (value or "").strip()
        if not cleaned:
            raise serializers.ValidationError("Last name is required.")
        return cleaned

    def validate_email(self, value):
        normalized = (value or "").strip().lower()
        qs = User.objects.exclude(pk=getattr(self.instance, "pk", None))
        if qs.filter(email__iexact=normalized).exists() or qs.filter(username__iexact=normalized).exists():
            raise serializers.ValidationError("Another Woofer account already uses this email.")
        return normalized

    def update(self, instance, validated_data):
        email = validated_data.get("email")
        if email:
            instance.email = email
            instance.username = email

        for field in ("first_name", "last_name"):
            if field in validated_data:
                setattr(instance, field, validated_data[field])

        instance.save(update_fields=["email", "username", "first_name", "last_name", "updated_at"])
        return instance
