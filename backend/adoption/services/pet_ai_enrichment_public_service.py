from __future__ import annotations

from django.conf import settings

from adoption.models import PetAIEnrichment
from adoption.services.field_normalizer_service import FieldNormalizerService
from adoption.services.pet_ai_enrichment_service import PetAIEnrichmentService


class PetAIEnrichmentPublicService:
    @staticmethod
    def approved_enrichment_for_pet(pet, *, require_public_read_enabled: bool = False):
        if require_public_read_enabled and not getattr(
            settings,
            "WOOFER_AI_PUBLIC_READ_ENABLED",
            False,
        ):
            return None

        enrichment = getattr(pet, "ai_enrichment", None)
        if enrichment is None:
            return None

        if enrichment.generation_status != PetAIEnrichment.GenerationStatus.GENERATED:
            return None

        if enrichment.review_status != PetAIEnrichment.ReviewStatus.APPROVED:
            return None

        if PetAIEnrichmentService.needs_refresh(pet):
            return None

        return enrichment

    @classmethod
    def approved_summary_for_pet(cls, pet, *, require_public_read_enabled: bool = False) -> str:
        enrichment = cls.approved_enrichment_for_pet(
            pet,
            require_public_read_enabled=require_public_read_enabled,
        )
        if enrichment is None:
            return ""
        return FieldNormalizerService.normalize_short_text(enrichment.summary)

    @classmethod
    def approved_detail_story_for_pet(cls, pet, *, require_public_read_enabled: bool = False) -> str:
        enrichment = cls.approved_enrichment_for_pet(
            pet,
            require_public_read_enabled=require_public_read_enabled,
        )
        if enrichment is None:
            return ""
        return FieldNormalizerService.normalize_long_text(
            enrichment.detail_story,
            strip_low_signal=False,
        )

    @staticmethod
    def build_for_pet(pet):
        enrichment = PetAIEnrichmentPublicService.approved_enrichment_for_pet(
            pet,
            require_public_read_enabled=True,
        )
        if enrichment is None:
            return None

        return {
            "summary": enrichment.summary,
            "detail_story": enrichment.detail_story,
            "fit_signals": enrichment.fit_signals,
            "generated_at": enrichment.generated_at.isoformat() if enrichment.generated_at else None,
        }
