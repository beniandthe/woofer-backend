from __future__ import annotations

import re
from textwrap import shorten

from adoption.services.field_normalizer_service import FieldNormalizerService
from adoption.services.pet_ai_enrichment_public_service import PetAIEnrichmentPublicService
from adoption.services.pet_enrichment_service import GENERIC_FUN_TAGLINES
from adoption.services.pet_taxonomy_presentation_service import PetTaxonomyPresentationService
from adoption.services.provider_content_separation_service import ProviderContentSeparationService
from adoption.services.ranking_reason_inference_service import RankingReasonInferenceService
from adoption.services.sentence_extraction_service import SentenceExtractionService


GENERIC_SUMMARY_PREFIXES = [
    "a pup with their own vibe.",
    "i'm bringing my own kind of energy.",
    "a cat with their own vibe.",
]


class PetDetailPresentationService:
    MAX_SUMMARY_LEN = 220

    @classmethod
    def build_for_pet(cls, pet) -> dict:
        separated = ProviderContentSeparationService.separate_description(pet.raw_description or "")
        pet_story_paragraphs = separated.pet_paragraphs
        approved_detail_story = PetAIEnrichmentPublicService.approved_detail_story_for_pet(pet)
        ai_story_paragraphs = (
            FieldNormalizerService.paragraphs_from_text(
                approved_detail_story,
                strip_low_signal=False,
            )
            if approved_detail_story
            else []
        )
        summary = cls._select_summary(pet, pet.ai_description, pet_story_paragraphs)
        source_paragraphs = ai_story_paragraphs or pet_story_paragraphs
        remaining_paragraphs = cls._drop_redundant_paragraphs(source_paragraphs, summary)

        return {
            "summary": summary,
            "description_paragraphs": remaining_paragraphs[:4],
            "breed_label": cls._breed_label(pet),
            "facts": cls._facts_for_pet(pet),
            "detail_note": cls._detail_note(summary, remaining_paragraphs, pet_story_paragraphs),
            "has_rescue_notes": bool(separated.rescue_paragraphs),
        }

    @classmethod
    def _select_summary(cls, pet, ai_description: str | None, description_paragraphs: list[str]) -> str:
        approved_ai_summary = PetAIEnrichmentPublicService.approved_summary_for_pet(pet)
        if approved_ai_summary:
            return RankingReasonInferenceService.blend_summary(
                pet,
                approved_ai_summary,
                max_length=cls.MAX_SUMMARY_LEN,
            )

        ai_description = FieldNormalizerService.normalize_short_text(ai_description or "")
        if ai_description and not cls._is_generic_summary(ai_description):
            return RankingReasonInferenceService.blend_summary(
                pet,
                ai_description,
                max_length=cls.MAX_SUMMARY_LEN,
            )

        if description_paragraphs:
            first_paragraph = description_paragraphs[0]
            sentence = SentenceExtractionService.first_sentence(first_paragraph)
            return RankingReasonInferenceService.blend_summary(
                pet,
                sentence or first_paragraph,
                max_length=cls.MAX_SUMMARY_LEN,
            )

        return RankingReasonInferenceService.blend_summary(
            pet,
            ai_description,
            max_length=cls.MAX_SUMMARY_LEN,
        )

    @classmethod
    def _drop_redundant_paragraphs(cls, paragraphs: list[str], summary: str) -> list[str]:
        if not summary:
            return paragraphs

        summary_key = cls._comparison_key(summary)
        remaining: list[str] = []

        for paragraph in paragraphs:
            paragraph_key = cls._comparison_key(paragraph)
            if paragraph_key and (
                paragraph_key == summary_key
                or paragraph_key.startswith(summary_key)
                or summary_key.endswith(paragraph_key)
            ):
                continue
            remaining.append(paragraph)

        return remaining

    @classmethod
    def _facts_for_pet(cls, pet) -> list[dict[str, str]]:
        facts: list[dict[str, str]] = []
        taxonomy = PetTaxonomyPresentationService.build_for_pet(pet)
        breed_label = taxonomy["breed_label"]
        if breed_label:
            facts.append({"label": "Breed", "value": breed_label})
        if getattr(pet, "age_group", ""):
            facts.append({"label": "Age", "value": taxonomy["age_label"]})
        if getattr(pet, "size", ""):
            facts.append({"label": "Size", "value": taxonomy["size_label"]})
        if getattr(pet, "sex", ""):
            facts.append({"label": "Sex", "value": taxonomy["sex_label"]})
        return facts

    @classmethod
    def _detail_note(
        cls,
        summary: str,
        remaining_paragraphs: list[str],
        pet_story_paragraphs: list[str],
    ) -> str:
        if remaining_paragraphs:
            return ""

        if not summary:
            return "This rescue shared a lighter profile for now, and Woofer will show more detail as updates come in."

        if len(pet_story_paragraphs) <= 1:
            return "This rescue shared a shorter profile for now, so Woofer is leading with the clearest details available."

        return ""

    @staticmethod
    def _breed_label(pet) -> str:
        return PetTaxonomyPresentationService.breed_label(
            primary=getattr(pet, "breed_primary", None),
            secondary=getattr(pet, "breed_secondary", None),
            is_mixed=bool(getattr(pet, "is_mixed", False)),
        )

    @staticmethod
    def _comparison_key(text: str) -> str:
        return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()

    @classmethod
    def _is_generic_summary(cls, summary: str) -> bool:
        lowered = summary.lower().strip()
        if any(lowered.startswith(prefix) for prefix in GENERIC_SUMMARY_PREFIXES):
            return True
        return any(tagline.lower() in lowered for tagline in GENERIC_FUN_TAGLINES)
