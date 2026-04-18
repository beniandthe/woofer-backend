from __future__ import annotations

from textwrap import shorten

from adoption.services.field_normalizer_service import FieldNormalizerService
from adoption.services.ranking_service import RankingService


class RankingReasonInferenceService:
    PRIORITY = [
        "PROFILE_HOME_MATCH",
        "PROFILE_ACTIVITY_MATCH",
        "PROFILE_EXPERIENCE_MATCH",
        "LONG_STAY_BOOST",
        "SENIOR_BOOST",
        "MEDICAL_BOOST",
        "RECENTLY_RETURNED_BOOST",
        "OVERLOOKED_GROUP_BOOST",
    ]

    SUMMARY_LEADS = {
        "PROFILE_HOME_MATCH": "Could fit comfortably into a smaller-home routine.",
        "PROFILE_ACTIVITY_MATCH": "Could be a strong match for a more active routine.",
        "PROFILE_EXPERIENCE_MATCH": "Feels especially approachable for a steady home.",
        "LONG_STAY_BOOST": "Still waiting for the right home.",
        "SENIOR_BOOST": "An older companion with a lot to offer.",
        "MEDICAL_BOOST": "Could be a great match for someone open to a little extra care.",
        "RECENTLY_RETURNED_BOOST": "Looking for a steadier next chapter.",
        "OVERLOOKED_GROUP_BOOST": "Easy to miss at first glance, but worth a closer look.",
    }

    FEED_SUMMARY_LEADS = {
        "PROFILE_HOME_MATCH": "I could fit comfortably into a smaller-home routine.",
        "PROFILE_ACTIVITY_MATCH": "I could be a strong match for a more active routine.",
        "PROFILE_EXPERIENCE_MATCH": "I may feel especially approachable in a steady home.",
        "LONG_STAY_BOOST": "I've been waiting for the right home.",
        "SENIOR_BOOST": "I'm an older companion with a lot to offer.",
        "MEDICAL_BOOST": "I could be a great match for someone open to a little extra care.",
        "RECENTLY_RETURNED_BOOST": "I'm looking for a steadier next chapter.",
        "OVERLOOKED_GROUP_BOOST": "I may be easy to miss at first glance, but I'm worth a closer look.",
    }

    @classmethod
    def summary_lead_for_pet(cls, pet) -> str:
        cached_reasons = getattr(pet, "_woofer_rank_reasons", None)
        if cached_reasons is not None:
            reasons = list(cached_reasons)
        else:
            try:
                reasons = RankingService.reasons_for_pet(pet)
            except AttributeError:
                reasons = []
        for reason in cls.PRIORITY:
            if reason in reasons:
                return cls.SUMMARY_LEADS[reason]
        return ""

    @classmethod
    def blend_summary(cls, pet, summary: str | None, *, max_length: int) -> str:
        lead = cls.summary_lead_for_pet(pet)
        normalized_summary = FieldNormalizerService.normalize_short_text(summary or "")

        if not lead:
            return shorten(normalized_summary, width=max_length, placeholder="...") if normalized_summary else ""

        if not normalized_summary:
            return lead

        if cls._is_redundant(lead, normalized_summary):
            return shorten(normalized_summary, width=max_length, placeholder="...")

        return shorten(f"{lead} {normalized_summary}", width=max_length, placeholder="...")

    @classmethod
    def blend_feed_summary(cls, pet, summary: str | None, *, max_length: int) -> str:
        lead = cls._feed_summary_lead_for_pet(pet)
        normalized_summary = FieldNormalizerService.normalize_short_text(summary or "")

        if not lead:
            return shorten(normalized_summary, width=max_length, placeholder="...") if normalized_summary else ""

        if not normalized_summary:
            return lead

        if cls._is_redundant(lead, normalized_summary):
            return shorten(normalized_summary, width=max_length, placeholder="...")

        return shorten(f"{lead} {normalized_summary}", width=max_length, placeholder="...")

    @classmethod
    def _feed_summary_lead_for_pet(cls, pet) -> str:
        cached_reasons = getattr(pet, "_woofer_rank_reasons", None)
        if cached_reasons is not None:
            reasons = list(cached_reasons)
        else:
            try:
                reasons = RankingService.reasons_for_pet(pet)
            except AttributeError:
                reasons = []
        for reason in cls.PRIORITY:
            if reason in reasons:
                return cls.FEED_SUMMARY_LEADS[reason]
        return ""

    @staticmethod
    def _is_redundant(lead: str, summary: str) -> bool:
        lead_key = FieldNormalizerService.normalize_short_text(lead).lower().rstrip(".")
        summary_key = FieldNormalizerService.normalize_short_text(summary).lower()
        return bool(lead_key and lead_key in summary_key)
