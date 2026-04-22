from __future__ import annotations

from rest_framework import serializers

from adoption.models import Application, ApplicationMessage, ApplicationPaymentRequest
from adoption.services.application_journey_service import ApplicationJourneyService
from adoption.services.application_process_service import ApplicationProcessService
from adoption.services.feed_card_presentation_service import FeedCardPresentationService
from adoption.services.media_hygiene_service import MediaHygieneService
from adoption.services.organization_connect_service import OrganizationConnectService
from adoption.services.payment_plan_service import PaymentPlanService


def _format_cents(amount_cents: int, currency: str) -> str:
    normalized_currency = str(currency or "usd").upper()
    amount = max(int(amount_cents or 0), 0) / 100
    return f"{normalized_currency} ${amount:,.2f}"


class ApplicationMessageRequestSerializer(serializers.Serializer):
    body = serializers.CharField(max_length=2000)


class ApplicationReviewStatusRequestSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Application.OrganizationReviewStatus.choices)


class ApplicationPaymentRequestCreateSerializer(serializers.Serializer):
    title = serializers.CharField(required=False, allow_blank=True, max_length=120)
    instructions = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    adoption_fee_cents = serializers.IntegerField(min_value=1)
    currency = serializers.CharField(required=False, allow_blank=True, max_length=3)


class ApplicationPaymentCheckoutSerializer(serializers.Serializer):
    success_url = serializers.CharField()
    cancel_url = serializers.CharField()


class ApplicationPaymentConfirmSerializer(serializers.Serializer):
    session_id = serializers.CharField()


class ApplicationMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ApplicationMessage
        fields = [
            "message_id",
            "sender_type",
            "sender_label",
            "kind",
            "body",
            "metadata",
            "created_at",
        ]


class ApplicationPaymentRequestSerializer(serializers.ModelSerializer):
    adoption_fee_display = serializers.SerializerMethodField()
    woofer_fee_display = serializers.SerializerMethodField()
    total_display = serializers.SerializerMethodField()
    checkout_ready = serializers.SerializerMethodField()

    class Meta:
        model = ApplicationPaymentRequest
        fields = [
            "payment_request_id",
            "title",
            "instructions",
            "requested_by_label",
            "status",
            "adoption_fee_cents",
            "adoption_fee_display",
            "woofer_fee_cents",
            "woofer_fee_display",
            "total_cents",
            "total_display",
            "currency",
            "checkout_url",
            "checkout_ready",
            "paid_at",
            "created_at",
        ]

    def get_adoption_fee_display(self, obj):
        return _format_cents(obj.adoption_fee_cents, obj.currency)

    def get_woofer_fee_display(self, obj):
        return _format_cents(obj.woofer_fee_cents, obj.currency)

    def get_total_display(self, obj):
        return _format_cents(obj.total_cents, obj.currency)

    def get_checkout_ready(self, obj):
        return bool(
            PaymentPlanService.stripe_enabled()
            and OrganizationConnectService.ready_for_payments(
                obj.application.organization
            )
        )


class _ApplicationHubBaseSerializer(serializers.ModelSerializer):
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
    organization_payouts = serializers.SerializerMethodField()
    messages = serializers.SerializerMethodField()
    payment_requests = serializers.SerializerMethodField()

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
            "organization_payouts",
            "journey",
            "messages",
            "payment_requests",
        ]

    def get_pet(self, obj):
        pet = obj.pet
        org = obj.organization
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
        return obj.handoff_payload or {}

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

    def get_organization_payouts(self, obj):
        return OrganizationConnectService.build_portal_state(obj.organization)

    def get_messages(self, obj):
        queryset = obj.messages.all().order_by("created_at")
        return ApplicationMessageSerializer(queryset, many=True).data

    def get_payment_requests(self, obj):
        queryset = obj.payment_requests.all().order_by("-created_at")
        return ApplicationPaymentRequestSerializer(queryset, many=True).data


class ApplicationHubDetailSerializer(_ApplicationHubBaseSerializer):
    pass


class OrganizationApplicationHubSerializer(_ApplicationHubBaseSerializer):
    organization_portal = serializers.SerializerMethodField()

    class Meta(_ApplicationHubBaseSerializer.Meta):
        fields = _ApplicationHubBaseSerializer.Meta.fields + [
            "organization_portal",
        ]

    def get_organization_portal(self, obj):
        return {
            "token_present": bool(obj.organization_access_token),
        }
