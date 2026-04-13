from rest_framework import serializers

from adoption.models import PetSeen


class PetPassRequestSerializer(serializers.Serializer):
    reason_code = serializers.ChoiceField(
        choices=PetSeen.PassReason.choices,
        required=False,
        allow_blank=True,
    )
    reason_note = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=255,
    )

    def validate(self, attrs):
        reason_code = attrs.get("reason_code", "")
        reason_note = attrs.get("reason_note", "")

        if reason_note and reason_code != PetSeen.PassReason.OTHER:
            raise serializers.ValidationError(
                {"reason_note": "A note can only be provided when reason_code is OTHER."}
            )

        if reason_code and reason_code != PetSeen.PassReason.OTHER and "reason_note" not in attrs:
            attrs["reason_note"] = ""

        if reason_code == PetSeen.PassReason.OTHER and "reason_note" not in attrs:
            attrs["reason_note"] = ""

        return attrs
