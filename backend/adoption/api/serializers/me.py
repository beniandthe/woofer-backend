from rest_framework import serializers
from accounts.models import User

class MeSerializer(serializers.ModelSerializer):
    user_id = serializers.CharField(source="id", read_only=True)

    class Meta:
        model = User
        fields = ["user_id", "username", "email", "first_name", "last_name", "auth_provider_id", "is_active"]
