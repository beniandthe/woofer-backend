from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Iterable

from django.conf import settings
from django.utils import timezone

from adoption.models import Pet, PetPhotoIntelligence
from adoption.services.field_normalizer_service import FieldNormalizerService
from adoption.services.media_hygiene_service import MediaHygieneService
from adoption.services.openai_pet_photo_client import OpenAIPetPhotoClient


class PetPhotoIntelligenceDisabledError(Exception):
    pass


@dataclass(frozen=True)
class PetPhotoIntelligencePayload:
    recommended_cover_index: int | None
    photo_reviews: list[dict[str, Any]]
    raw_response: dict[str, Any]


class PetPhotoIntelligenceService:
    PROMPT_VERSION = "beta-17.3-v1"
    MAX_PHOTOS = 3
    MAX_CAPTION_LEN = 120
    ALLOWED_FLAGS = set(OpenAIPetPhotoClient.QUALITY_FLAGS)

    @classmethod
    def build_snapshot(cls, pet: Pet) -> dict[str, Any]:
        cleaned_photos = MediaHygieneService.shortlist_candidate_photo_urls(
            getattr(pet, "photos", []) or [],
            limit=cls.MAX_PHOTOS,
        )
        limited_photos = [
            {
                "index": index,
                "url": url,
            }
            for index, url in enumerate(cleaned_photos)
        ]
        return {
            "pet_id": str(pet.pet_id),
            "name": pet.name,
            "species": pet.species,
            "breed_primary": pet.breed_primary or "",
            "breed_secondary": pet.breed_secondary or "",
            "organization_name": getattr(pet.organization, "name", ""),
            "photos": limited_photos,
        }

    @classmethod
    def source_hash_for_pet(cls, pet: Pet) -> str:
        snapshot = cls.build_snapshot(pet)
        payload = json.dumps(snapshot, sort_keys=True, ensure_ascii=True)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    @classmethod
    def can_generate_for_pet(cls, pet: Pet) -> bool:
        return bool(cls.build_snapshot(pet)["photos"])

    @classmethod
    def generate_for_pet(
        cls,
        pet: Pet,
        *,
        client: Any | None = None,
    ) -> tuple[PetPhotoIntelligencePayload, dict[str, Any], str]:
        if not getattr(settings, "WOOFER_AI_PHOTO_INTELLIGENCE_ENABLED", False):
            raise PetPhotoIntelligenceDisabledError(
                "WOOFER_AI_PHOTO_INTELLIGENCE_ENABLED is disabled."
            )

        if not cls.can_generate_for_pet(pet):
            raise ValueError("Pet must have at least one photo before photo intelligence can run.")

        snapshot = cls.build_snapshot(pet)
        source_hash = cls.source_hash_for_pet(pet)
        client = client or OpenAIPetPhotoClient.from_settings()
        result = client.generate_photo_intelligence(snapshot)
        payload = cls._normalize_result(result, snapshot=snapshot)
        return payload, snapshot, source_hash

    @classmethod
    def save_generated_payload(
        cls,
        pet: Pet,
        *,
        payload: PetPhotoIntelligencePayload,
        snapshot: dict[str, Any],
        source_hash: str,
        model_name: str,
        auto_approve: bool = False,
    ) -> PetPhotoIntelligence:
        review_status = (
            PetPhotoIntelligence.ReviewStatus.APPROVED
            if auto_approve
            else PetPhotoIntelligence.ReviewStatus.PENDING
        )
        reviewed_at = timezone.now() if auto_approve else None
        generated_at = timezone.now()

        intelligence, _ = PetPhotoIntelligence.objects.update_or_create(
            pet=pet,
            defaults={
                "provider": PetPhotoIntelligence.Provider.OPENAI,
                "model_name": model_name,
                "prompt_version": cls.PROMPT_VERSION,
                "source_hash": source_hash,
                "generation_status": PetPhotoIntelligence.GenerationStatus.GENERATED,
                "review_status": review_status,
                "image_count": len(snapshot.get("photos") or []),
                "recommended_cover_index": payload.recommended_cover_index,
                "photo_reviews": payload.photo_reviews,
                "input_snapshot": snapshot,
                "output_payload": payload.raw_response,
                "error_message": "",
                "generated_at": generated_at,
                "reviewed_at": reviewed_at,
            },
        )
        return intelligence

    @classmethod
    def record_failure(
        cls,
        pet: Pet,
        *,
        error_message: str,
        snapshot: dict[str, Any] | None = None,
        source_hash: str = "",
        model_name: str = "",
    ) -> PetPhotoIntelligence:
        intelligence, _ = PetPhotoIntelligence.objects.update_or_create(
            pet=pet,
            defaults={
                "provider": PetPhotoIntelligence.Provider.OPENAI,
                "model_name": model_name,
                "prompt_version": cls.PROMPT_VERSION,
                "source_hash": source_hash,
                "generation_status": PetPhotoIntelligence.GenerationStatus.FAILED,
                "review_status": PetPhotoIntelligence.ReviewStatus.PENDING,
                "image_count": len((snapshot or {}).get("photos") or []),
                "recommended_cover_index": None,
                "photo_reviews": [],
                "input_snapshot": snapshot or {},
                "output_payload": {},
                "error_message": FieldNormalizerService.normalize_short_text(error_message)[:255],
                "generated_at": None,
                "reviewed_at": None,
            },
        )
        return intelligence

    @classmethod
    def needs_refresh(cls, pet: Pet) -> bool:
        intelligence = getattr(pet, "photo_intelligence", None)
        if intelligence is None:
            return True
        if intelligence.generation_status != PetPhotoIntelligence.GenerationStatus.GENERATED:
            return True
        return intelligence.source_hash != cls.source_hash_for_pet(pet)

    @classmethod
    def analyze_pet(
        cls,
        pet: Pet,
        *,
        client: Any | None = None,
        force: bool = False,
        auto_approve: bool = False,
        dry_run: bool = False,
    ) -> tuple[PetPhotoIntelligence | None, bool]:
        if not force and not cls.needs_refresh(pet):
            return getattr(pet, "photo_intelligence", None), False

        payload, snapshot, source_hash = cls.generate_for_pet(pet, client=client)
        model_name = getattr(client or OpenAIPetPhotoClient.from_settings(), "model", "")

        if dry_run:
            return None, True

        intelligence = cls.save_generated_payload(
            pet,
            payload=payload,
            snapshot=snapshot,
            source_hash=source_hash,
            model_name=model_name,
            auto_approve=auto_approve,
        )
        return intelligence, True

    @classmethod
    def select_candidates(cls, pets: Iterable[Pet]) -> list[Pet]:
        return [pet for pet in pets if cls.can_generate_for_pet(pet)]

    @classmethod
    def _normalize_result(
        cls,
        result: dict[str, Any],
        *,
        snapshot: dict[str, Any],
    ) -> PetPhotoIntelligencePayload:
        photo_map = {
            int(photo["index"]): str(photo["url"])
            for photo in snapshot.get("photos") or []
            if isinstance(photo, dict) and "index" in photo and "url" in photo
        }

        recommended_cover_index = result.get("recommended_cover_index")
        if not isinstance(recommended_cover_index, int) or recommended_cover_index not in photo_map:
            recommended_cover_index = None

        photo_reviews: list[dict[str, Any]] = []
        seen_indexes = set()
        for raw_review in result.get("photo_reviews") or []:
            if not isinstance(raw_review, dict):
                continue

            index = raw_review.get("index")
            if not isinstance(index, int) or index not in photo_map or index in seen_indexes:
                continue

            caption = FieldNormalizerService.normalize_short_text(raw_review.get("caption") or "")
            if not caption:
                continue

            flags: list[str] = []
            seen_flags = set()
            for raw_flag in raw_review.get("quality_flags") or []:
                flag = FieldNormalizerService.normalize_short_text(raw_flag or "").lower()
                if not flag or flag not in cls.ALLOWED_FLAGS or flag in seen_flags:
                    continue
                seen_flags.add(flag)
                flags.append(flag)

            seen_indexes.add(index)
            photo_reviews.append(
                {
                    "index": index,
                    "url": photo_map[index],
                    "caption": caption[: cls.MAX_CAPTION_LEN].rstrip(),
                    "quality_flags": flags,
                }
            )

        photo_reviews.sort(key=lambda review: review["index"])

        return PetPhotoIntelligencePayload(
            recommended_cover_index=recommended_cover_index,
            photo_reviews=photo_reviews,
            raw_response=result.get("_raw_response") or {},
        )
