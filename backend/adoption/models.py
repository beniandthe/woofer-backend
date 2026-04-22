import secrets
import uuid
from django.conf import settings
from django.db import models
from django.utils import timezone


def verification_asset_upload_to(instance, filename):
    extension = ""
    if "." in filename:
        extension = filename[filename.rfind(".") :]
    return (
        f"verification/{instance.profile.user_id}/"
        f"{instance.kind.lower()}/{uuid.uuid4().hex}{extension}"
    )


def application_access_token_default():
    return secrets.token_urlsafe(24)


class PetQuerySet(models.QuerySet):
    def with_card_context(self):
        return self.select_related("organization", "risk", "ai_enrichment", "photo_intelligence")

    def publicly_visible(self):
        from adoption.services.launch_market_service import LaunchMarketService

        queryset = self.filter(
            status=Pet.Status.ACTIVE,
            publish_state=Pet.PublishState.PUBLISHED,
        )
        return LaunchMarketService.filter_pet_queryset(queryset)

    def with_feed_context(self):
        return (
            self.select_related("organization", "risk", "ai_enrichment", "photo_intelligence").only(
                "pet_id",
                "organization_id",
                "name",
                "species",
                "age_group",
                "size",
                "sex",
                "breed_primary",
                "breed_secondary",
                "is_mixed",
                "photos",
                "raw_description",
                "ai_description",
                "temperament_tags",
                "special_needs_flags",
                "apply_url",
                "apply_hint",
                "listed_at",
                "organization__organization_id",
                "organization__name",
                "organization__location",
                "organization__latitude",
                "organization__longitude",
                "risk__pet_id",
                "risk__is_long_stay",
                "risk__is_senior",
                "risk__is_medical",
                "risk__is_overlooked_breed_group",
                "risk__recently_returned",
                "ai_enrichment__pet_id",
                "ai_enrichment__summary",
                "ai_enrichment__fit_signals",
                "ai_enrichment__generation_status",
                "ai_enrichment__review_status",
                "ai_enrichment__generated_at",
                "photo_intelligence__pet_id",
                "photo_intelligence__recommended_cover_index",
                "photo_intelligence__photo_reviews",
                "photo_intelligence__source_hash",
                "photo_intelligence__generation_status",
                "photo_intelligence__review_status",
            )
        )

    def active_for_feed(self):
        return self.with_feed_context().publicly_visible()


class InterestQuerySet(models.QuerySet):
    def for_user_list(self, user):
        from adoption.services.launch_market_service import LaunchMarketService

        return (
            self.select_related("pet", "pet__organization", "pet__risk", "pet__ai_enrichment")
            .only(
                "interest_id",
                "created_at",
                "pet__pet_id",
                "pet__organization_id",
                "pet__name",
                "pet__species",
                "pet__age_group",
                "pet__size",
                "pet__sex",
                "pet__listed_at",
                "pet__breed_primary",
                "pet__breed_secondary",
                "pet__is_mixed",
                "pet__photos",
                "pet__raw_description",
                "pet__ai_description",
                "pet__temperament_tags",
                "pet__special_needs_flags",
                "pet__organization__organization_id",
                "pet__organization__name",
                "pet__organization__location",
                "pet__risk__pet_id",
                "pet__risk__is_long_stay",
                "pet__risk__is_senior",
                "pet__risk__is_medical",
                "pet__risk__is_overlooked_breed_group",
                "pet__risk__recently_returned",
                "pet__ai_enrichment__pet_id",
                "pet__ai_enrichment__summary",
                "pet__ai_enrichment__fit_signals",
                "pet__ai_enrichment__generation_status",
                "pet__ai_enrichment__review_status",
                "pet__ai_enrichment__generated_at",
            )
            .filter(user=user)
            .filter(
                pet__status=Pet.Status.ACTIVE,
                pet__publish_state=Pet.PublishState.PUBLISHED,
            )
            .filter(LaunchMarketService.organization_q(prefix="pet__organization__"))
            .order_by("-created_at")
        )


class ApplicationQuerySet(models.QuerySet):
    def with_list_context(self):
        return (
            self.select_related("pet", "organization", "pet__risk", "pet__ai_enrichment")
            .prefetch_related("payment_requests")
            .only(
                "application_id",
                "user_id",
                "pet_id",
                "organization_id",
                "email_status",
                "organization_review_status",
                "organization_reviewed_at",
                "payload",
                "handoff_payload",
                "created_at",
                "pet__pet_id",
                "pet__organization_id",
                "pet__name",
                "pet__species",
                "pet__age_group",
                "pet__size",
                "pet__sex",
                "pet__listed_at",
                "pet__breed_primary",
                "pet__breed_secondary",
                "pet__is_mixed",
                "pet__photos",
                "pet__ai_description",
                "pet__temperament_tags",
                "pet__special_needs_flags",
                "pet__apply_url",
                "pet__apply_hint",
                "pet__raw_description",
                "pet__adoption_fee",
                "pet__adoption_requirements",
                "organization__organization_id",
                "organization__name",
                "organization__contact_email",
                "organization__location",
                "organization__adoption_process",
                "organization__adoption_url",
                "organization__meet_pets",
                "organization__is_common_application_accepted",
                "pet__risk__pet_id",
                "pet__risk__is_long_stay",
                "pet__risk__is_senior",
                "pet__risk__is_medical",
                "pet__risk__is_overlooked_breed_group",
                "pet__risk__recently_returned",
                "pet__ai_enrichment__pet_id",
                "pet__ai_enrichment__summary",
                "pet__ai_enrichment__fit_signals",
                "pet__ai_enrichment__generation_status",
                "pet__ai_enrichment__review_status",
                "pet__ai_enrichment__generated_at",
            )
        )

    def for_user_list(self, user):
        return self.with_list_context().filter(user=user).order_by("-created_at")


class Organization(models.Model):
    class ConnectStatus(models.TextChoices):
        NOT_STARTED = "NOT_STARTED"
        ONBOARDING = "ONBOARDING"
        ACTION_REQUIRED = "ACTION_REQUIRED"
        READY = "READY"

    organization_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    source = models.CharField(max_length=50)  # PETFINDER, RESCUEGROUPS (enum later)
    source_org_id = models.CharField(max_length=255)  # provider org id
    name = models.CharField(max_length=255)
    contact_email = models.EmailField(blank=True, null=True)
    location = models.CharField(max_length=255, blank=True, null=True)
    is_active = models.BooleanField(default=True)
    postal_code = models.CharField(max_length=20, blank=True, default="")
    adoption_process = models.TextField(blank=True, default="")
    adoption_url = models.URLField(blank=True, default="")
    meet_pets = models.TextField(blank=True, default="")
    is_common_application_accepted = models.BooleanField(default=False)
    stripe_connected_account_id = models.CharField(max_length=255, blank=True, default="")
    stripe_connect_status = models.CharField(
        max_length=24,
        choices=ConnectStatus.choices,
        default=ConnectStatus.NOT_STARTED,
    )
    stripe_connect_requirements = models.JSONField(default=list, blank=True)
    stripe_connect_details_submitted = models.BooleanField(default=False)
    stripe_connect_payouts_enabled = models.BooleanField(default=False)
    stripe_connect_transfers_enabled = models.BooleanField(default=False)
    stripe_connect_last_checked_at = models.DateTimeField(null=True, blank=True)
    stripe_connect_onboarding_started_at = models.DateTimeField(null=True, blank=True)
    stripe_connect_ready_at = models.DateTimeField(null=True, blank=True)
    stripe_connect_last_error = models.CharField(max_length=255, blank=True, default="")

    # Geocoding v0 (12.5)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    geo_source = models.CharField(max_length=32, blank=True, default="")  # e.g. ZIP
    geo_updated_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["source", "source_org_id"],
                name="uniq_org_source_provider_id"),
        ]

        indexes = [
            models.Index(fields=["is_active"]),
            models.Index(
                fields=["latitude", "longitude"],
                name="org_geo_bbox_idx",
                condition=models.Q(latitude__isnull=False, longitude__isnull=False),
            ),
        ]

        def __str__(self):
            return self.name


class OrganizationMembership(models.Model):
    class Role(models.TextChoices):
        OWNER = "OWNER"
        ADMIN = "ADMIN"
        MEMBER = "MEMBER"

    class Status(models.TextChoices):
        PENDING = "PENDING"
        ACTIVE = "ACTIVE"
        SUSPENDED = "SUSPENDED"

    membership_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="organization_memberships",
    )
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.OWNER)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    title = models.CharField(max_length=120, blank=True, default="")
    approval_note = models.CharField(max_length=255, blank=True, default="")
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "user"],
                name="uniq_org_membership_org_user",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "status"]),
            models.Index(fields=["organization", "status"]),
        ]

    def __str__(self):
        return f"{self.organization.name} · {self.user.email}"


class Pet(models.Model):
    class Species(models.TextChoices):
        DOG = "DOG"
        CAT = "CAT"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE"
        INACTIVE = "INACTIVE"

    class ListingKind(models.TextChoices):
        ADOPTABLE_PET = "ADOPTABLE_PET"
        FOSTER_APPEAL = "FOSTER_APPEAL"
        ORG_PROMO = "ORG_PROMO"
        INCOMPLETE = "INCOMPLETE"
        UNKNOWN = "UNKNOWN"

    class PublishState(models.TextChoices):
        PUBLISHED = "PUBLISHED"
        HELD = "HELD"
        ALT_USAGE = "ALT_USAGE"
        INACTIVE = "INACTIVE"

    pet_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    objects = PetQuerySet.as_manager()

    source = models.CharField(max_length=50)  
    external_id = models.CharField(max_length=255)
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name="pets")

    name = models.CharField(max_length=255)
    species = models.CharField(max_length=10, choices=Species.choices, default=Species.DOG)

    age_group = models.CharField(max_length=20, blank=True, null=True)  
    size = models.CharField(max_length=5, blank=True, null=True)       
    sex = models.CharField(max_length=20, blank=True, null=True)

    breed_primary = models.CharField(max_length=255, blank=True, null=True)
    breed_secondary = models.CharField(max_length=255, blank=True, null=True)
    is_mixed = models.BooleanField(default=False)
    apply_url = models.URLField(blank=True, default="")
    apply_hint = models.CharField(max_length=255, blank=True, default="")
    adoption_fee = models.CharField(max_length=120, blank=True, default="")
    adoption_requirements = models.JSONField(default=list, blank=True)
    
    # keep simple for MVP, can normalize later
    photos = models.JSONField(default=list, blank=True)
    raw_description = models.TextField(blank=True, null=True)
    ai_description = models.TextField(blank=True, null=True)
    temperament_tags = models.JSONField(default=list, blank=True)
    special_needs_flags = models.JSONField(default=list, blank=True)
    listing_kind = models.CharField(
        max_length=32,
        choices=ListingKind.choices,
        default=ListingKind.ADOPTABLE_PET,
    )
    publish_state = models.CharField(
        max_length=16,
        choices=PublishState.choices,
        default=PublishState.PUBLISHED,
    )
    quality_flags = models.JSONField(default=list, blank=True)
    quality_checked_at = models.DateTimeField(null=True, blank=True)

    listed_at = models.DateTimeField(blank=True, null=True)
    last_seen_at = models.DateTimeField(blank=True, null=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["source", "external_id"],
                name="uniq_pet_source_external_id",
            ),
        ]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["publish_state"]),
            models.Index(fields=["species"]),
            models.Index(fields=["listed_at"]),
            models.Index(
                fields=["-listed_at", "-pet_id"],
                name="pet_public_feed_idx",
                condition=models.Q(status="ACTIVE", publish_state="PUBLISHED"),
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.species})"


class PetAIEnrichment(models.Model):
    class Provider(models.TextChoices):
        OPENAI = "OPENAI"

    class GenerationStatus(models.TextChoices):
        PENDING = "PENDING"
        GENERATED = "GENERATED"
        FAILED = "FAILED"

    class ReviewStatus(models.TextChoices):
        PENDING = "PENDING"
        APPROVED = "APPROVED"
        REJECTED = "REJECTED"

    pet = models.OneToOneField(
        Pet,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="ai_enrichment",
    )
    provider = models.CharField(
        max_length=16,
        choices=Provider.choices,
        default=Provider.OPENAI,
    )
    model_name = models.CharField(max_length=64, blank=True, default="")
    prompt_version = models.CharField(max_length=32, blank=True, default="")
    source_hash = models.CharField(max_length=64, blank=True, default="")
    generation_status = models.CharField(
        max_length=16,
        choices=GenerationStatus.choices,
        default=GenerationStatus.PENDING,
    )
    review_status = models.CharField(
        max_length=16,
        choices=ReviewStatus.choices,
        default=ReviewStatus.PENDING,
    )
    summary = models.TextField(blank=True, default="")
    detail_story = models.TextField(blank=True, default="")
    fit_signals = models.JSONField(default=list, blank=True)
    input_snapshot = models.JSONField(default=dict, blank=True)
    output_payload = models.JSONField(default=dict, blank=True)
    error_message = models.CharField(max_length=255, blank=True, default="")
    generated_at = models.DateTimeField(null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["generation_status"]),
            models.Index(fields=["review_status"]),
            models.Index(fields=["generated_at"]),
        ]

    def __str__(self):
        return f"{self.pet.name} AI enrichment"


class PetPhotoIntelligence(models.Model):
    class Provider(models.TextChoices):
        OPENAI = "OPENAI"

    class GenerationStatus(models.TextChoices):
        PENDING = "PENDING"
        GENERATED = "GENERATED"
        FAILED = "FAILED"

    class ReviewStatus(models.TextChoices):
        PENDING = "PENDING"
        APPROVED = "APPROVED"
        REJECTED = "REJECTED"

    pet = models.OneToOneField(
        Pet,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="photo_intelligence",
    )
    provider = models.CharField(
        max_length=16,
        choices=Provider.choices,
        default=Provider.OPENAI,
    )
    model_name = models.CharField(max_length=64, blank=True, default="")
    prompt_version = models.CharField(max_length=32, blank=True, default="")
    source_hash = models.CharField(max_length=64, blank=True, default="")
    generation_status = models.CharField(
        max_length=16,
        choices=GenerationStatus.choices,
        default=GenerationStatus.PENDING,
    )
    review_status = models.CharField(
        max_length=16,
        choices=ReviewStatus.choices,
        default=ReviewStatus.PENDING,
    )
    image_count = models.PositiveSmallIntegerField(default=0)
    recommended_cover_index = models.PositiveSmallIntegerField(null=True, blank=True)
    photo_reviews = models.JSONField(default=list, blank=True)
    input_snapshot = models.JSONField(default=dict, blank=True)
    output_payload = models.JSONField(default=dict, blank=True)
    error_message = models.CharField(max_length=255, blank=True, default="")
    generated_at = models.DateTimeField(null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["generation_status"]),
            models.Index(fields=["review_status"]),
            models.Index(fields=["generated_at"]),
        ]

    def __str__(self):
        return f"{self.pet.name} photo intelligence"


class ProviderPetListing(models.Model):
    listing_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    source = models.CharField(max_length=50)
    external_id = models.CharField(max_length=255)
    organization_source_org_id = models.CharField(max_length=255, blank=True, default="")
    pet = models.OneToOneField(
        Pet,
        on_delete=models.SET_NULL,
        related_name="provider_listing",
        null=True,
        blank=True,
    )
    raw_payload = models.JSONField(default=dict, blank=True)
    normalized_payload = models.JSONField(default=dict, blank=True)
    listing_kind = models.CharField(
        max_length=32,
        choices=Pet.ListingKind.choices,
        default=Pet.ListingKind.UNKNOWN,
    )
    publish_state = models.CharField(
        max_length=16,
        choices=Pet.PublishState.choices,
        default=Pet.PublishState.HELD,
    )
    quality_flags = models.JSONField(default=list, blank=True)
    clean_eval_streak = models.PositiveSmallIntegerField(default=0)
    needs_review = models.BooleanField(default=True)
    first_seen_at = models.DateTimeField(default=timezone.now)
    last_seen_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["source", "external_id"],
                name="uniq_provider_pet_listing_source_external_id",
            ),
        ]
        indexes = [
            models.Index(fields=["publish_state"]),
            models.Index(fields=["listing_kind"]),
        ]

    def __str__(self):
        return f"{self.source}:{self.external_id}"


class ProviderPetListingEvent(models.Model):
    class TransitionKind(models.TextChoices):
        INITIAL_CLASSIFICATION = "INITIAL_CLASSIFICATION"
        PROMOTED = "PROMOTED"
        DEMOTED = "DEMOTED"
        RECLASSIFIED = "RECLASSIFIED"
        PENDING_PROMOTION = "PENDING_PROMOTION"

    class DecisionSource(models.TextChoices):
        INGEST = "INGEST"
        BACKFILL = "BACKFILL"

    event_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    listing = models.ForeignKey(
        ProviderPetListing,
        on_delete=models.CASCADE,
        related_name="events",
    )
    decision_source = models.CharField(
        max_length=16,
        choices=DecisionSource.choices,
        default=DecisionSource.INGEST,
    )
    transition_kind = models.CharField(
        max_length=32,
        choices=TransitionKind.choices,
    )
    from_publish_state = models.CharField(max_length=16, blank=True, default="")
    to_publish_state = models.CharField(max_length=16, blank=True, default="")
    from_listing_kind = models.CharField(max_length=32, blank=True, default="")
    to_listing_kind = models.CharField(max_length=32, blank=True, default="")
    quality_flags = models.JSONField(default=list, blank=True)
    note = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["-created_at"], name="listing_event_recent_idx"),
            models.Index(fields=["transition_kind"]),
            models.Index(fields=["decision_source"]),
        ]

    def __str__(self):
        return f"{self.listing.source}:{self.listing.external_id}:{self.transition_kind}"


class AdopterProfile(models.Model):
    class HomeType(models.TextChoices):
        APARTMENT = "APARTMENT"
        HOUSE = "HOUSE"
        OTHER = "OTHER"

    class HousingStatus(models.TextChoices):
        OWN = "OWN"
        RENT = "RENT"
        OTHER = "OTHER"

    class ActivityLevel(models.TextChoices):
        LOW = "LOW"
        MED = "MED"
        HIGH = "HIGH"

    class ExperienceLevel(models.TextChoices):
        NEW = "NEW"
        SOME = "SOME"
        EXPERIENCED = "EXPERIENCED"

    class WorkSchedule(models.TextChoices):
        REMOTE = "REMOTE"
        HYBRID = "HYBRID"
        ONSITE = "ONSITE"
        FLEXIBLE = "FLEXIBLE"
        SHIFT = "SHIFT"
        OTHER = "OTHER"

    class DefaultFeedMode(models.TextChoices):
        BEST_MATCH = "best_match"
        NEWEST = "newest"
        OVERLOOKED = "overlooked"
        NEARBY = "nearby"

    class VerificationStatus(models.TextChoices):
        NOT_STARTED = "NOT_STARTED"
        IN_REVIEW = "IN_REVIEW"
        VERIFIED = "VERIFIED"

    class IdentityVerificationProvider(models.TextChoices):
        STRIPE_IDENTITY = "STRIPE_IDENTITY"

    class VerificationAccessStatus(models.TextChoices):
        NOT_REQUESTED = "NOT_REQUESTED"
        REQUESTED = "REQUESTED"
        INVITED = "INVITED"
        ACTIVE = "ACTIVE"

    class VerificationPaymentStatus(models.TextChoices):
        NONE = "NONE"
        PENDING = "PENDING"
        PAID = "PAID"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="adopter_profile",
    )

    home_type = models.CharField(
        max_length=20,
        choices=HomeType.choices,
        default=HomeType.OTHER,
    )
    housing_status = models.CharField(
        max_length=20,
        choices=HousingStatus.choices,
        default=HousingStatus.OTHER,
    )
    has_kids = models.BooleanField(default=False)
    has_dogs = models.BooleanField(default=False)
    has_cats = models.BooleanField(default=False)
    display_name = models.CharField(max_length=80, blank=True, default="")
    profile_headline = models.CharField(max_length=140, blank=True, default="")
    bio = models.TextField(blank=True, default="")
    hometown_label = models.CharField(max_length=120, blank=True, default="")
    has_fenced_yard = models.BooleanField(default=False)
    past_pets_summary = models.TextField(blank=True, default="")
    primary_caregiver_name = models.CharField(max_length=120, blank=True, default="")
    secondary_caregiver_name = models.CharField(max_length=120, blank=True, default="")
    phone_number = models.CharField(max_length=32, blank=True, default="")
    address_line_1 = models.CharField(max_length=255, blank=True, default="")
    address_line_2 = models.CharField(max_length=255, blank=True, default="")
    city = models.CharField(max_length=120, blank=True, default="")
    state_region = models.CharField(max_length=120, blank=True, default="")
    home_postal_code = models.CharField(max_length=20, blank=True, default="")
    work_schedule = models.CharField(
        max_length=20,
        choices=WorkSchedule.choices,
        default=WorkSchedule.OTHER,
    )
    activity_level = models.CharField(
        max_length=10,
        choices=ActivityLevel.choices,
        default=ActivityLevel.MED,
    )
    experience_level = models.CharField(
        max_length=15,
        choices=ExperienceLevel.choices,
        default=ExperienceLevel.SOME,
    )
    notify_new_matches = models.BooleanField(default=True)
    notify_application_updates = models.BooleanField(default=True)
    notify_liked_pet_updates = models.BooleanField(default=True)
    notify_woofer_tips = models.BooleanField(default=False)
    default_feed_mode = models.CharField(
        max_length=20,
        choices=DefaultFeedMode.choices,
        default=DefaultFeedMode.BEST_MATCH,
    )
    play_landing_intro = models.BooleanField(default=True)
    reduced_motion = models.BooleanField(default=False)
    id_verification_status = models.CharField(
        max_length=20,
        choices=VerificationStatus.choices,
        default=VerificationStatus.NOT_STARTED,
    )
    id_verification_provider = models.CharField(max_length=32, blank=True, default="")
    stripe_identity_verification_session_id = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )
    stripe_identity_last_verification_report_id = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )
    id_verification_verified_at = models.DateTimeField(null=True, blank=True)
    id_verification_last_checked_at = models.DateTimeField(null=True, blank=True)
    id_verification_last_error = models.CharField(max_length=255, blank=True, default="")
    housing_verification_status = models.CharField(
        max_length=20,
        choices=VerificationStatus.choices,
        default=VerificationStatus.NOT_STARTED,
    )
    verification_access_status = models.CharField(
        max_length=20,
        choices=VerificationAccessStatus.choices,
        default=VerificationAccessStatus.NOT_REQUESTED,
    )
    verification_payment_status = models.CharField(
        max_length=20,
        choices=VerificationPaymentStatus.choices,
        default=VerificationPaymentStatus.NONE,
    )
    verification_beta_requested_at = models.DateTimeField(null=True, blank=True)

    preferences = models.JSONField(default=dict, blank=True)
    last_home_visit_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class AdopterVerificationAsset(models.Model):
    class Kind(models.TextChoices):
        ID_DOCUMENT = "ID_DOCUMENT"
        RESIDENCE_PROOF = "RESIDENCE_PROOF"
        HOME_PHOTO = "HOME_PHOTO"

    asset_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey(
        AdopterProfile,
        on_delete=models.CASCADE,
        related_name="verification_assets",
    )
    kind = models.CharField(max_length=32, choices=Kind.choices)
    file = models.FileField(upload_to=verification_asset_upload_to)
    original_name = models.CharField(max_length=255, blank=True, default="")
    content_type = models.CharField(max_length=120, blank=True, default="")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["kind", "-uploaded_at"]),
            models.Index(fields=["profile", "kind"]),
        ]


class WooferPayment(models.Model):
    class Kind(models.TextChoices):
        FULL_VERIFICATION = "FULL_VERIFICATION"
        DONATION = "DONATION"

    class Provider(models.TextChoices):
        STRIPE = "STRIPE"

    class Status(models.TextChoices):
        PENDING = "PENDING"
        PAID = "PAID"
        CANCELED = "CANCELED"
        FAILED = "FAILED"
        EXPIRED = "EXPIRED"

    payment_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey(
        AdopterProfile,
        on_delete=models.CASCADE,
        related_name="payments",
        null=True,
        blank=True,
    )
    kind = models.CharField(max_length=32, choices=Kind.choices)
    provider = models.CharField(
        max_length=20,
        choices=Provider.choices,
        default=Provider.STRIPE,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    amount_cents = models.PositiveIntegerField()
    currency = models.CharField(max_length=3, default="usd")
    stripe_checkout_session_id = models.CharField(max_length=255, blank=True, default="")
    stripe_payment_intent_id = models.CharField(max_length=255, blank=True, default="")
    checkout_url = models.URLField(max_length=2000, blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["kind", "status", "-created_at"]),
            models.Index(fields=["profile", "kind", "-created_at"]),
            models.Index(fields=["stripe_checkout_session_id"]),
        ]


class Interest(models.Model):
    class NotificationStatus(models.TextChoices):
        PENDING = "PENDING"
        SENT = "SENT"
        FAILED = "FAILED"

    interest_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    objects = InterestQuerySet.as_manager()

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="interests")
    pet = models.ForeignKey(Pet, on_delete=models.CASCADE, related_name="interests")
    notification_status = models.CharField(max_length=20, choices=NotificationStatus.choices, default=NotificationStatus.PENDING)

    created_at = models.DateTimeField(auto_now_add=True)
    notification_attempted_at = models.DateTimeField(null=True, blank=True)


    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "pet"], name="uniq_interest_user_pet"),
        ]
        indexes = [
            models.Index(fields=["created_at"]),
            models.Index(fields=["notification_status"]),
            models.Index(fields=["user", "-created_at"], name="interest_user_created_idx"),
        ]


class Application(models.Model):
    """
    Lean MVP: structured handoff record only (not a full workflow).
    """
    class EmailStatus(models.TextChoices):
        SENT = "SENT"
        FAILED = "FAILED"

    class OrganizationReviewStatus(models.TextChoices):
        NEW = "NEW"
        SEEN = "SEEN"
        UNDER_REVIEW = "UNDER_REVIEW"
        
    application_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    objects = ApplicationQuerySet.as_manager()

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="applications")
    pet = models.ForeignKey(Pet, on_delete=models.CASCADE, related_name="applications")
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name="applications")
    email_status = models.CharField(max_length=10, choices=EmailStatus.choices, default=EmailStatus.SENT,)
    organization_review_status = models.CharField(
        max_length=20,
        choices=OrganizationReviewStatus.choices,
        default=OrganizationReviewStatus.NEW,
    )
    organization_reviewed_at = models.DateTimeField(null=True, blank=True)
    organization_access_token = models.CharField(
        max_length=64,
        default=application_access_token_default,
        blank=True,
    )
    payload = models.JSONField(default=dict, blank=True)  # adopter entered fields for handoff
    profile_snapshot = models.JSONField(default=dict, blank=True)
    handoff_payload = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "pet"], name="uniq_application_user_pet"),
        ]
        indexes = [
            models.Index(fields=["created_at"]),
            models.Index(fields=["email_status"]),
            models.Index(fields=["user", "-created_at"], name="application_user_created_idx"),
            models.Index(fields=["organization_access_token"]),
        ]


class ApplicationMessage(models.Model):
    class SenderType(models.TextChoices):
        ADOPTER = "ADOPTER"
        ORGANIZATION = "ORGANIZATION"
        SYSTEM = "SYSTEM"

    class Kind(models.TextChoices):
        NOTE = "NOTE"
        STATUS_UPDATE = "STATUS_UPDATE"
        PAYMENT_UPDATE = "PAYMENT_UPDATE"

    message_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender_type = models.CharField(max_length=20, choices=SenderType.choices)
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.NOTE)
    sender_label = models.CharField(max_length=120, blank=True, default="")
    body = models.TextField()
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["application", "created_at"]),
            models.Index(fields=["sender_type", "created_at"]),
        ]


class ApplicationPaymentRequest(models.Model):
    class Status(models.TextChoices):
        OPEN = "OPEN"
        PAID = "PAID"
        CANCELED = "CANCELED"
        FAILED = "FAILED"
        EXPIRED = "EXPIRED"

    payment_request_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name="payment_requests",
    )
    title = models.CharField(max_length=120, default="Adoption payment")
    instructions = models.TextField(blank=True, default="")
    requested_by_label = models.CharField(max_length=120, blank=True, default="")
    adoption_fee_cents = models.PositiveIntegerField()
    woofer_fee_cents = models.PositiveIntegerField(default=0)
    total_cents = models.PositiveIntegerField()
    currency = models.CharField(max_length=3, default="usd")
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
    )
    stripe_checkout_session_id = models.CharField(max_length=255, blank=True, default="")
    stripe_payment_intent_id = models.CharField(max_length=255, blank=True, default="")
    checkout_url = models.URLField(max_length=2000, blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["application", "-created_at"]),
            models.Index(fields=["status", "-created_at"]),
            models.Index(fields=["stripe_checkout_session_id"]),
        ]


class RiskClassification(models.Model):
    pet = models.OneToOneField(Pet, on_delete=models.CASCADE, primary_key=True, related_name="risk")

    is_long_stay = models.BooleanField(default=False)
    is_senior = models.BooleanField(default=False)
    is_medical = models.BooleanField(default=False)
    is_overlooked_breed_group = models.BooleanField(default=False)
    recently_returned = models.BooleanField(default=False)

    notes = models.TextField(blank=True, null=True)
    updated_at = models.DateTimeField(auto_now=True)


class VisibilityScore(models.Model):
    pet = models.OneToOneField(Pet, on_delete=models.CASCADE, primary_key=True, related_name="visibility")

    base_score = models.FloatField(default=0.0)
    boost_long_stay = models.FloatField(default=0.0)
    boost_risk = models.FloatField(default=0.0)
    boost_returned = models.FloatField(default=0.0)
    penalty_high_adopt_prob = models.FloatField(default=0.0)  
    final_score = models.FloatField(default=0.0)

    computed_at = models.DateTimeField(auto_now=True)


class ProviderSyncState(models.Model):
    """
    Tracks ingestion lifecycle state per provider.
    Canon: lightweight, auditable, no provider schema leakage.
    """

    PROVIDER_CHOICES = [
        ("RESCUEGROUPS", "RescueGroups"),
        # future providers go here
    ]

    lock_acquired_at = models.DateTimeField(null=True, blank=True)
    lock_owner = models.CharField(max_length=128, null=True, blank=True)

    provider = models.CharField(max_length=32, choices=PROVIDER_CHOICES, unique=True)

    last_run_started_at = models.DateTimeField(null=True, blank=True)
    last_run_finished_at = models.DateTimeField(null=True, blank=True)
    last_success_at = models.DateTimeField(null=True, blank=True)

    last_mode = models.CharField(
        max_length=16,
        choices=[("FULL", "Full"), ("INCREMENTAL", "Incremental")],
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.provider} sync state"
