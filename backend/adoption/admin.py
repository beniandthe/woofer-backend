from django.contrib import admin

from .models import (
    AdopterProfile,
    Application,
    Interest,
    Organization,
    OrganizationMembership,
    Pet,
    PetAIEnrichment,
    RiskClassification,
    VisibilityScore,
    WooferPayment,
)


class PetAIEnrichmentInline(admin.StackedInline):
    model = PetAIEnrichment
    extra = 0
    can_delete = False
    show_change_link = True
    verbose_name_plural = "AI enrichment"
    fields = (
        "provider",
        "model_name",
        "prompt_version",
        "generation_status",
        "review_status",
        "generated_at",
        "reviewed_at",
        "summary",
        "detail_story",
        "fit_signals",
        "source_hash",
        "error_message",
    )
    readonly_fields = fields


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ("name", "source", "source_org_id", "location", "is_active")
    search_fields = ("name", "source_org_id", "contact_email")
    list_filter = ("source", "is_active")


@admin.register(OrganizationMembership)
class OrganizationMembershipAdmin(admin.ModelAdmin):
    list_display = ("organization", "user", "role", "status", "verified_at", "created_at")
    search_fields = ("organization__name", "user__email", "user__username")
    list_filter = ("role", "status")


@admin.register(Pet)
class PetAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "species",
        "status",
        "publish_state",
        "ai_generation_status",
        "ai_review_status",
        "source",
        "external_id",
        "organization",
    )
    search_fields = ("name", "external_id", "breed_primary", "breed_secondary")
    list_filter = ("species", "status", "publish_state", "source")
    inlines = (PetAIEnrichmentInline,)
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "name",
                    "organization",
                    "species",
                    "status",
                    "publish_state",
                    "source",
                    "external_id",
                ),
            },
        ),
        (
            "Pet content",
            {
                "fields": ("raw_description",),
            },
        ),
        (
            "Legacy fallback content",
            {
                "fields": ("ai_description",),
                "description": (
                    "Older deterministic fallback copy. Woofer now prefers Pet AI Enrichment "
                    "when approved enrichment is available."
                ),
                "classes": ("collapse",),
            },
        ),
        (
            "Pet facts",
            {
                "fields": (
                    "age_group",
                    "size",
                    "sex",
                    "breed_primary",
                    "breed_secondary",
                    "is_mixed",
                    "temperament_tags",
                    "special_needs_flags",
                    "photos",
                ),
            },
        ),
        (
            "Adoption",
            {
                "fields": (
                    "apply_url",
                    "apply_hint",
                    "adoption_fee",
                    "adoption_requirements",
                    "listed_at",
                    "last_seen_at",
                ),
            },
        ),
    )

    @admin.display(description="AI gen")
    def ai_generation_status(self, obj):
        enrichment = getattr(obj, "ai_enrichment", None)
        if enrichment is None:
            return "-"
        return enrichment.generation_status

    @admin.display(description="AI review")
    def ai_review_status(self, obj):
        enrichment = getattr(obj, "ai_enrichment", None)
        if enrichment is None:
            return "-"
        return enrichment.review_status


@admin.register(PetAIEnrichment)
class PetAIEnrichmentAdmin(admin.ModelAdmin):
    list_display = (
        "pet",
        "provider",
        "generation_status",
        "review_status",
        "model_name",
        "prompt_version",
        "generated_at",
    )
    search_fields = ("pet__name", "pet__external_id", "summary")
    list_filter = ("provider", "generation_status", "review_status", "model_name")
    readonly_fields = (
        "pet",
        "provider",
        "model_name",
        "prompt_version",
        "source_hash",
        "generation_status",
        "review_status",
        "summary",
        "detail_story",
        "fit_signals",
        "input_snapshot",
        "output_payload",
        "error_message",
        "generated_at",
        "reviewed_at",
        "updated_at",
    )


@admin.register(Interest)
class InterestAdmin(admin.ModelAdmin):
    list_display = ("interest_id", "user", "pet", "notification_status", "created_at")
    search_fields = ("user__username", "user__email", "pet__name")
    list_filter = ("notification_status",)


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ("application_id", "user", "pet", "organization", "created_at")
    search_fields = ("user__username", "user__email", "pet__name", "organization__name")


@admin.register(AdopterProfile)
class AdopterProfileAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "home_type",
        "has_kids",
        "has_dogs",
        "has_cats",
        "activity_level",
        "experience_level",
    )


@admin.register(WooferPayment)
class WooferPaymentAdmin(admin.ModelAdmin):
    list_display = (
        "payment_id",
        "kind",
        "status",
        "profile",
        "amount_cents",
        "currency",
        "paid_at",
        "created_at",
    )
    search_fields = (
        "payment_id",
        "stripe_checkout_session_id",
        "stripe_payment_intent_id",
        "profile__user__email",
    )
    list_filter = ("kind", "status", "currency")


@admin.register(RiskClassification)
class RiskClassificationAdmin(admin.ModelAdmin):
    list_display = (
        "pet",
        "is_long_stay",
        "is_senior",
        "is_medical",
        "is_overlooked_breed_group",
        "recently_returned",
    )


@admin.register(VisibilityScore)
class VisibilityScoreAdmin(admin.ModelAdmin):
    list_display = ("pet", "final_score", "computed_at")
