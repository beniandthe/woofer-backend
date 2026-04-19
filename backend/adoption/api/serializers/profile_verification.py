from rest_framework import serializers

from adoption.models import AdopterVerificationAsset


class VerificationAssetUploadSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=AdopterVerificationAsset.Kind.choices)
    file = serializers.FileField()


class IdentityVerificationStartSerializer(serializers.Serializer):
    return_url = serializers.CharField()


class IdentityVerificationConfirmSerializer(serializers.Serializer):
    session_id = serializers.CharField(required=False, allow_blank=True)
