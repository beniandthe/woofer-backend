from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Optional

from adoption.models import Pet
from adoption.services.description_sanitizer_service import DescriptionSanitizerService


FOSTER_PATTERNS = [
    "forever foster",
    "looking for a foster",
    "needs a foster",
    "foster needed",
    "seeking a foster",
    "foster home",
]

ORG_PROMO_PATTERNS = [
    "paypal",
    "venmo",
    "zelle",
    "cashapp",
    "fundraiser",
    "donate",
    "donation",
    "po box",
    "volunteer",
    "support our rescue",
]

WEAK_NAME_PATTERNS = {
    "",
    "dog",
    "cat",
    "pet",
    "available",
    "foster",
    "unknown",
}


@dataclass(frozen=True)
class ListingQualityDecision:
    listing_kind: str
    publish_state: str
    quality_flags: list[str]


class ListingQualityService:
    MIN_DESCRIPTION_CHARS = 80
    MIN_MEANINGFUL_NAME_CHARS = 2
    MIN_STRUCTURED_DETAIL_FIELDS = 2

    @classmethod
    def evaluate_canonical_pet(cls, pet: dict[str, Any]) -> ListingQualityDecision:
        return cls._evaluate_fields(
            status=pet.get("status"),
            name=pet.get("name"),
            raw_description=pet.get("raw_description"),
            photos=pet.get("photos"),
            age_group=pet.get("age_group"),
            size=pet.get("size"),
            sex=pet.get("sex"),
            breed_primary=pet.get("breed_primary"),
            breed_secondary=pet.get("breed_secondary"),
            apply_hint=pet.get("apply_hint"),
        )

    @classmethod
    def evaluate_pet_model(cls, pet: Pet) -> ListingQualityDecision:
        return cls._evaluate_fields(
            status=pet.status,
            name=pet.name,
            raw_description=pet.raw_description,
            photos=pet.photos,
            age_group=pet.age_group,
            size=pet.size,
            sex=pet.sex,
            breed_primary=pet.breed_primary,
            breed_secondary=pet.breed_secondary,
            apply_hint=pet.apply_hint,
        )

    @classmethod
    def _evaluate_fields(
        cls,
        *,
        status: Optional[str],
        name: Optional[str],
        raw_description: Optional[str],
        photos: Optional[Iterable[str]],
        age_group: Optional[str],
        size: Optional[str],
        sex: Optional[str],
        breed_primary: Optional[str],
        breed_secondary: Optional[str],
        apply_hint: Optional[str],
    ) -> ListingQualityDecision:
        quality_flags: list[str] = []

        description = cls._normalize_text(raw_description)
        normalized_name = cls._normalize_text(name)
        supporting_text = " ".join(
            part for part in [normalized_name, description, cls._normalize_text(apply_hint)] if part
        )
        photo_count = len([photo for photo in (photos or []) if isinstance(photo, str) and photo.strip()])

        if photo_count == 0:
            quality_flags.append("NO_PHOTOS")

        if not description:
            quality_flags.append("EMPTY_DESCRIPTION")
        elif len(description) < cls.MIN_DESCRIPTION_CHARS:
            quality_flags.append("THIN_DESCRIPTION")

        if cls._is_weak_name(normalized_name):
            quality_flags.append("WEAK_NAME")

        if cls._matches_any(supporting_text, FOSTER_PATTERNS):
            quality_flags.append("FOSTER_APPEAL")

        org_promo_hits = cls._count_matches(supporting_text, ORG_PROMO_PATTERNS)
        if org_promo_hits >= 2:
            quality_flags.append("ORG_PROMO")

        if cls._structured_detail_count(age_group, size, sex, breed_primary, breed_secondary) < cls.MIN_STRUCTURED_DETAIL_FIELDS:
            quality_flags.append("SPARSE_STRUCTURED_DETAILS")

        if (status or "").upper() != Pet.Status.ACTIVE:
            return ListingQualityDecision(
                listing_kind=Pet.ListingKind.UNKNOWN,
                publish_state=Pet.PublishState.INACTIVE,
                quality_flags=cls._dedupe_flags(quality_flags + ["PROVIDER_INACTIVE"]),
            )

        if "FOSTER_APPEAL" in quality_flags:
            return ListingQualityDecision(
                listing_kind=Pet.ListingKind.FOSTER_APPEAL,
                publish_state=Pet.PublishState.ALT_USAGE,
                quality_flags=cls._dedupe_flags(quality_flags),
            )

        if "ORG_PROMO" in quality_flags:
            return ListingQualityDecision(
                listing_kind=Pet.ListingKind.ORG_PROMO,
                publish_state=Pet.PublishState.ALT_USAGE,
                quality_flags=cls._dedupe_flags(quality_flags),
            )

        blocking_incomplete = {
            "NO_PHOTOS",
            "EMPTY_DESCRIPTION",
            "WEAK_NAME",
        }
        if blocking_incomplete.intersection(quality_flags):
            return ListingQualityDecision(
                listing_kind=Pet.ListingKind.INCOMPLETE,
                publish_state=Pet.PublishState.HELD,
                quality_flags=cls._dedupe_flags(quality_flags),
            )

        if "THIN_DESCRIPTION" in quality_flags and "SPARSE_STRUCTURED_DETAILS" in quality_flags:
            return ListingQualityDecision(
                listing_kind=Pet.ListingKind.INCOMPLETE,
                publish_state=Pet.PublishState.HELD,
                quality_flags=cls._dedupe_flags(quality_flags),
            )

        return ListingQualityDecision(
            listing_kind=Pet.ListingKind.ADOPTABLE_PET,
            publish_state=Pet.PublishState.PUBLISHED,
            quality_flags=cls._dedupe_flags(quality_flags),
        )

    @staticmethod
    def _normalize_text(value: Optional[str]) -> str:
        return DescriptionSanitizerService.normalize_for_analysis(value)

    @classmethod
    def _is_weak_name(cls, normalized_name: str) -> bool:
        stripped = normalized_name.strip(" -_")
        return len(stripped) < cls.MIN_MEANINGFUL_NAME_CHARS or stripped in WEAK_NAME_PATTERNS

    @staticmethod
    def _matches_any(text: str, patterns: Iterable[str]) -> bool:
        return any(pattern in text for pattern in patterns)

    @staticmethod
    def _count_matches(text: str, patterns: Iterable[str]) -> int:
        return sum(1 for pattern in patterns if pattern in text)

    @staticmethod
    def _structured_detail_count(*values: Optional[str]) -> int:
        return sum(1 for value in values if value is not None and str(value).strip())

    @staticmethod
    def _dedupe_flags(flags: Iterable[str]) -> list[str]:
        ordered: list[str] = []
        seen = set()
        for flag in flags:
            if not flag or flag in seen:
                continue
            seen.add(flag)
            ordered.append(flag)
        return ordered
