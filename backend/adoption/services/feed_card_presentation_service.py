from __future__ import annotations

import re
from textwrap import shorten

from adoption.services.field_normalizer_service import FieldNormalizerService
from adoption.services.pet_enrichment_service import DEFAULT_FUN_TAGLINES
from adoption.services.pet_taxonomy_presentation_service import PetTaxonomyPresentationService
from adoption.services.provider_content_separation_service import ProviderContentSeparationService


GENERIC_SUMMARY_PREFIXES = [
    "a pup with their own vibe.",
    "a cat with their own vibe.",
]


class FeedCardPresentationService:
    MAX_SUMMARY_LEN = 160
    LIGHT_PROFILE_FALLBACK = "This rescue has shared a lighter profile so far."

    @classmethod
    def build_for_pet(cls, pet) -> dict[str, str]:
        taxonomy = PetTaxonomyPresentationService.build_for_pet(pet)
        return {
            "summary": cls._select_summary(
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
    def _select_summary(cls, ai_description: str | None, raw_description: str | None) -> str:
        ai_description = FieldNormalizerService.normalize_short_text(ai_description or "")
        if ai_description and not cls._is_generic_summary(ai_description):
            return shorten(ai_description, width=cls.MAX_SUMMARY_LEN, placeholder="...")

        separated = ProviderContentSeparationService.separate_description(raw_description or "")
        if separated.pet_paragraphs:
            first_paragraph = separated.pet_paragraphs[0]
            sentence = cls._first_sentence(first_paragraph)
            candidate = shorten(sentence or first_paragraph, width=cls.MAX_SUMMARY_LEN, placeholder="...")
            if candidate:
                return candidate

        return cls.LIGHT_PROFILE_FALLBACK

    @classmethod
    def _is_generic_summary(cls, summary: str) -> bool:
        lowered = summary.lower().strip()
        if any(lowered.startswith(prefix) for prefix in GENERIC_SUMMARY_PREFIXES):
            return True
        return any(tagline.lower() in lowered for tagline in DEFAULT_FUN_TAGLINES)

    @staticmethod
    def _first_sentence(paragraph: str) -> str:
        parts = re.split(r"(?<=[.!?])\s+", paragraph.strip(), maxsplit=1)
        return parts[0].strip() if parts else paragraph.strip()
