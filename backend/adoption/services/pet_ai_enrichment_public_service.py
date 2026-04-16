from __future__ import annotations

from django.conf import settings

from adoption.models import PetAIEnrichment
from adoption.services.pet_ai_enrichment_service import PetAIEnrichmentService


class PetAIEnrichmentPublicService:
    @staticmethod
    def build_for_pet(pet):
        if not getattr(settings, "WOOFER_AI_PUBLIC_READ_ENABLED", False):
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

        return {
            "summary": enrichment.summary,
            "fit_signals": enrichment.fit_signals,
            "generated_at": enrichment.generated_at.isoformat() if enrichment.generated_at else None,
        }
