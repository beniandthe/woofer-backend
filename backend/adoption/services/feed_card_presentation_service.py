from __future__ import annotations

from adoption.services.field_normalizer_service import FieldNormalizerService
from adoption.services.pet_ai_enrichment_public_service import PetAIEnrichmentPublicService
from adoption.services.pet_enrichment_service import (
    GENERIC_FUN_TAGLINES,
    PetEnrichmentService,
)
from adoption.services.pet_taxonomy_presentation_service import PetTaxonomyPresentationService
from adoption.services.ranking_reason_inference_service import RankingReasonInferenceService


GENERIC_SUMMARY_PREFIXES = [
    "a pup with their own vibe.",
    "i'm bringing my own kind of energy.",
    "a cat with their own vibe.",
]


class FeedCardPresentationService:
    MAX_SUMMARY_LEN = 280
    LIGHT_PROFILE_FALLBACK = "My rescue has only shared a lighter profile so far, but I'm still worth getting to know."

    @classmethod
    def build_for_pet(cls, pet) -> dict[str, str]:
        taxonomy = PetTaxonomyPresentationService.build_for_pet(pet)
        return {
            "summary": cls._select_summary(
                pet,
                getattr(pet, "ai_description", ""),
                getattr(pet, "raw_description", ""),
            ),
            "species_label": taxonomy["species_label"],
            "age_label": taxonomy["age_label"],
            "size_label": taxonomy["size_label"],
            "sex_label": taxonomy["sex_label"],
            "breed_label": taxonomy["breed_label"],
            "temperament_labels": taxonomy["temperament_labels"],
            "support_need_labels": taxonomy["support_need_labels"],
        }

    @classmethod
    def _select_summary(cls, pet, ai_description: str | None, raw_description: str | None) -> str:
        approved_ai_summary = PetAIEnrichmentPublicService.approved_summary_for_pet(pet)
        if approved_ai_summary:
            return RankingReasonInferenceService.blend_feed_summary(
                pet,
                PetEnrichmentService.to_first_person_summary(
                    approved_ai_summary,
                    pet_name=getattr(pet, "name", ""),
                    species=getattr(pet, "species", ""),
                ),
                max_length=cls.MAX_SUMMARY_LEN,
            )

        generated_from_story = PetEnrichmentService.generate_first_person_feed_summary(
            raw_description or "",
            pet_name=getattr(pet, "name", ""),
            species=getattr(pet, "species", ""),
        )
        if generated_from_story:
            return RankingReasonInferenceService.blend_feed_summary(
                pet,
                generated_from_story,
                max_length=cls.MAX_SUMMARY_LEN,
            )

        ai_description = FieldNormalizerService.normalize_short_text(ai_description or "")
        if ai_description and not cls._is_generic_summary(ai_description):
            return RankingReasonInferenceService.blend_feed_summary(
                pet,
                PetEnrichmentService.to_first_person_summary(
                    ai_description,
                    pet_name=getattr(pet, "name", ""),
                    species=getattr(pet, "species", ""),
                ),
                max_length=cls.MAX_SUMMARY_LEN,
            )

        return RankingReasonInferenceService.blend_feed_summary(
            pet,
            cls.LIGHT_PROFILE_FALLBACK,
            max_length=cls.MAX_SUMMARY_LEN,
        )

    @classmethod
    def _is_generic_summary(cls, summary: str) -> bool:
        lowered = summary.lower().strip()
        if any(lowered.startswith(prefix) for prefix in GENERIC_SUMMARY_PREFIXES):
            return True
        return any(tagline.lower() in lowered for tagline in GENERIC_FUN_TAGLINES)
