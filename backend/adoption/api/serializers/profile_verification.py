from rest_framework import serializers

from adoption.models import AdopterVerificationAsset


class VerificationAssetUploadSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=AdopterVerificationAsset.Kind.choices)
    file = serializers.FileField()
