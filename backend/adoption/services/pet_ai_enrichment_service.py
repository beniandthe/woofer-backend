from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Any, Iterable

from django.conf import settings
from django.utils import timezone

from adoption.models import Pet, PetAIEnrichment
from adoption.services.field_normalizer_service import FieldNormalizerService
from adoption.services.openai_pet_enrichment_client import OpenAIPetEnrichmentClient
from adoption.services.sentence_extraction_service import (
    PROTECTED_ABBREVIATIONS_RE,
    PROTECTED_PERIOD,
)


class PetAIEnrichmentDisabledError(Exception):
    pass


@dataclass(frozen=True)
class PetAIEnrichmentPayload:
    summary: str
    detail_story: str
    fit_signals: list[dict[str, str]]
    raw_response: dict[str, Any]


class PetAIEnrichmentService:
    PROMPT_VERSION = "beta-18.0-v2"
    MAX_SUMMARY_LEN = 280
    MAX_FIT_SIGNALS = 4
    ALLOWED_SIGNAL_KINDS = {"strength", "consideration", "ask_rescue"}

    @classmethod
    def build_snapshot(cls, pet: Pet) -> dict[str, Any]:
        return {
            "pet_id": str(pet.pet_id),
            "name": pet.name,
            "species": pet.species,
            "age_group": pet.age_group or "",
            "size": pet.size or "",
            "sex": pet.sex or "",
            "breed_primary": pet.breed_primary or "",
            "breed_secondary": pet.breed_secondary or "",
            "is_mixed": bool(pet.is_mixed),
            "organization_name": getattr(pet.organization, "name", ""),
            "organization_location": getattr(pet.organization, "location", ""),
            "adoption_fee": pet.adoption_fee or "",
            "adoption_requirements": pet.adoption_requirements or [],
            "raw_description": pet.raw_description or "",
            "temperament_tags": pet.temperament_tags or [],
            "special_needs_flags": pet.special_needs_flags or [],
        }

    @classmethod
    def source_hash_for_pet(cls, pet: Pet) -> str:
        snapshot = cls.build_snapshot(pet)
        payload = json.dumps(snapshot, sort_keys=True, ensure_ascii=True)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    @classmethod
    def can_generate_for_pet(cls, pet: Pet) -> bool:
        return bool(getattr(pet, "raw_description", "").strip())

    @classmethod
    def generate_for_pet(
        cls,
        pet: Pet,
        *,
        client: Any | None = None,
    ) -> tuple[PetAIEnrichmentPayload, dict[str, Any], str]:
        if not getattr(settings, "WOOFER_AI_ENRICHMENT_ENABLED", False):
            raise PetAIEnrichmentDisabledError("WOOFER_AI_ENRICHMENT_ENABLED is disabled.")

        if not cls.can_generate_for_pet(pet):
            raise ValueError("Pet must have a raw description before AI enrichment can run.")

        snapshot = cls.build_snapshot(pet)
        source_hash = cls.source_hash_for_pet(pet)
        client = client or OpenAIPetEnrichmentClient.from_settings()
        result = client.generate_pet_enrichment(snapshot)
        payload = cls._normalize_result(result)
        return payload, snapshot, source_hash

    @classmethod
    def save_generated_payload(
        cls,
        pet: Pet,
        *,
        payload: PetAIEnrichmentPayload,
        snapshot: dict[str, Any],
        source_hash: str,
        model_name: str,
        auto_approve: bool = False,
    ) -> PetAIEnrichment:
        review_status = (
            PetAIEnrichment.ReviewStatus.APPROVED
            if auto_approve
            else PetAIEnrichment.ReviewStatus.PENDING
        )
        reviewed_at = timezone.now() if auto_approve else None
        generated_at = timezone.now()

        enrichment, _ = PetAIEnrichment.objects.update_or_create(
            pet=pet,
            defaults={
                "provider": PetAIEnrichment.Provider.OPENAI,
                "model_name": model_name,
                "prompt_version": cls.PROMPT_VERSION,
                "source_hash": source_hash,
                "generation_status": PetAIEnrichment.GenerationStatus.GENERATED,
                "review_status": review_status,
                "summary": payload.summary,
                "detail_story": payload.detail_story,
                "fit_signals": payload.fit_signals,
                "input_snapshot": snapshot,
                "output_payload": payload.raw_response,
                "error_message": "",
                "generated_at": generated_at,
                "reviewed_at": reviewed_at,
            },
        )
        return enrichment

    @classmethod
    def record_failure(
        cls,
        pet: Pet,
        *,
        error_message: str,
        snapshot: dict[str, Any] | None = None,
        source_hash: str = "",
        model_name: str = "",
    ) -> PetAIEnrichment:
        enrichment, _ = PetAIEnrichment.objects.update_or_create(
            pet=pet,
            defaults={
                "provider": PetAIEnrichment.Provider.OPENAI,
                "model_name": model_name,
                "prompt_version": cls.PROMPT_VERSION,
                "source_hash": source_hash,
                "generation_status": PetAIEnrichment.GenerationStatus.FAILED,
                "review_status": PetAIEnrichment.ReviewStatus.PENDING,
                "summary": "",
                "detail_story": "",
                "fit_signals": [],
                "input_snapshot": snapshot or {},
                "output_payload": {},
                "error_message": FieldNormalizerService.normalize_short_text(error_message)[:255],
                "generated_at": None,
                "reviewed_at": None,
            },
        )
        return enrichment

    @classmethod
    def needs_refresh(cls, pet: Pet) -> bool:
        enrichment = getattr(pet, "ai_enrichment", None)
        if enrichment is None:
            return True
        if enrichment.generation_status != PetAIEnrichment.GenerationStatus.GENERATED:
            return True
        return enrichment.source_hash != cls.source_hash_for_pet(pet)

    @classmethod
    def enrich_pet(
        cls,
        pet: Pet,
        *,
        client: Any | None = None,
        force: bool = False,
        auto_approve: bool = False,
        dry_run: bool = False,
    ) -> tuple[PetAIEnrichment | None, bool]:
        if not force and not cls.needs_refresh(pet):
            return getattr(pet, "ai_enrichment", None), False

        payload, snapshot, source_hash = cls.generate_for_pet(pet, client=client)
        model_name = getattr(client or OpenAIPetEnrichmentClient.from_settings(), "model", "")

        if dry_run:
            return None, True

        enrichment = cls.save_generated_payload(
            pet,
            payload=payload,
            snapshot=snapshot,
            source_hash=source_hash,
            model_name=model_name,
            auto_approve=auto_approve,
        )
        return enrichment, True

    @classmethod
    def select_candidates(cls, pets: Iterable[Pet]) -> list[Pet]:
        return [pet for pet in pets if cls.can_generate_for_pet(pet)]

    @classmethod
    def _normalize_result(cls, result: dict[str, Any]) -> PetAIEnrichmentPayload:
        summary = FieldNormalizerService.normalize_short_text(result.get("summary") or "")
        if not summary:
            raise ValueError("AI enrichment response did not include a summary.")
        summary = cls._trim_summary_to_complete_sentences(summary)

        detail_story = FieldNormalizerService.normalize_long_text(
            result.get("detail_story") or "",
            strip_low_signal=False,
        )
        detail_story = cls._drop_incomplete_trailing_fragment(detail_story)
        if not detail_story:
            detail_story = summary

        fit_signals: list[dict[str, str]] = []
        seen = set()
        for raw_signal in result.get("fit_signals") or []:
            if not isinstance(raw_signal, dict):
                continue
            label = FieldNormalizerService.normalize_short_text(raw_signal.get("label") or "")
            kind = FieldNormalizerService.normalize_short_text(raw_signal.get("kind") or "").lower()
            if not label or kind not in cls.ALLOWED_SIGNAL_KINDS:
                continue
            key = (label.lower(), kind)
            if key in seen:
                continue
            seen.add(key)
            fit_signals.append({"label": label[:64], "kind": kind})
            if len(fit_signals) >= cls.MAX_FIT_SIGNALS:
                break

        return PetAIEnrichmentPayload(
            summary=summary,
            detail_story=detail_story,
            fit_signals=fit_signals,
            raw_response=result.get("_raw_response") or {},
        )

    @classmethod
    def _trim_summary_to_complete_sentences(cls, summary: str) -> str:
        summary = (summary or "").strip()
        if len(summary) <= cls.MAX_SUMMARY_LEN:
            return cls._drop_incomplete_trailing_fragment(summary)

        protected = PROTECTED_ABBREVIATIONS_RE.sub(
            lambda match: match.group(0).replace(".", PROTECTED_PERIOD),
            summary,
        )
        sentences = [
            sentence.replace(PROTECTED_PERIOD, ".").strip()
            for sentence in re.split(r"(?<=[.!?])\s+", protected)
            if sentence.strip()
        ]

        selected: list[str] = []
        current_len = 0
        for sentence in sentences:
            next_len = current_len + (1 if selected else 0) + len(sentence)
            if next_len > cls.MAX_SUMMARY_LEN:
                break
            selected.append(sentence)
            current_len = next_len

        if selected:
            return " ".join(selected).strip()

        shortened = summary[: cls.MAX_SUMMARY_LEN].rstrip()
        if " " in shortened:
            shortened = shortened.rsplit(" ", 1)[0].rstrip(",;:-")
        return cls._drop_incomplete_trailing_fragment(shortened.rstrip())

    @staticmethod
    def _drop_incomplete_trailing_fragment(summary: str) -> str:
        summary = (summary or "").strip()
        if not summary:
            return ""
        if summary[-1] in ".!?":
            return summary

        last_terminal = max(summary.rfind("."), summary.rfind("!"), summary.rfind("?"))
        if last_terminal != -1:
            repaired = summary[: last_terminal + 1].strip()
            if repaired:
                return repaired

        shortened = summary.rstrip(",;:-")
        if " " in shortened:
            shortened = shortened.rsplit(" ", 1)[0].rstrip(",;:-")
        return shortened.strip()
