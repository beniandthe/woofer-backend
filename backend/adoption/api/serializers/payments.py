from rest_framework import serializers


class FullVerificationCheckoutSerializer(serializers.Serializer):
    success_url = serializers.CharField()
    cancel_url = serializers.CharField()


class DonationCheckoutSerializer(serializers.Serializer):
    amount_cents = serializers.IntegerField(min_value=1)
    success_url = serializers.CharField()
    cancel_url = serializers.CharField()


class CheckoutConfirmSerializer(serializers.Serializer):
    session_id = serializers.CharField()
