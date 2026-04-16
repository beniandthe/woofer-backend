from __future__ import annotations

from collections import defaultdict
from typing import Any

from django.utils import timezone

from adoption.models import PetAIEnrichment, PetPhotoIntelligence
from adoption.services.pet_ai_enrichment_service import PetAIEnrichmentService
from adoption.services.pet_photo_intelligence_service import PetPhotoIntelligenceService


class EnrichmentReviewError(Exception):
    pass


class EnrichmentReviewNotFoundError(EnrichmentReviewError):
    pass


class EnrichmentReviewValidationError(EnrichmentReviewError):
    pass


class EnrichmentReviewService:
    ASSET_TEXT = "TEXT"
    ASSET_PHOTO = "PHOTO"
    VALID_ASSET_TYPES = {ASSET_TEXT, ASSET_PHOTO}

    REVIEWABLE_GENERATION_STATUS = "GENERATED"

    @classmethod
    def build_dashboard(
        cls,
        *,
        asset_type: str | None = None,
        review_status: str | None = None,
        generation_status: str | None = None,
        stale_only: bool = False,
        limit: int = 25,
    ) -> dict[str, Any]:
        normalized_asset_type = cls._normalize_asset_type(asset_type)
        normalized_review_status = (review_status or "").strip().upper()
        normalized_generation_status = (generation_status or "").strip().upper()

        all_items = cls._load_items(asset_type=normalized_asset_type)
        filtered_items = cls._filter_items(
            all_items,
            review_status=normalized_review_status,
            generation_status=normalized_generation_status,
            stale_only=stale_only,
        )

        return {
            "summary": cls._build_summary(all_items),
            "filters": {
                "asset_type": normalized_asset_type or "",
                "review_status": normalized_review_status,
                "generation_status": normalized_generation_status,
                "stale_only": bool(stale_only),
                "limit": limit,
            },
            "items": filtered_items[:limit],
        }

    @classmethod
    def review_asset(
        cls,
        *,
        pet_id: str,
        asset_type: str,
        action: str,
    ) -> dict[str, Any]:
        normalized_asset_type = cls._normalize_asset_type(asset_type)
        normalized_action = (action or "").strip().upper()
        if normalized_action not in {"APPROVE", "REJECT"}:
            raise EnrichmentReviewValidationError("Unsupported review action.")

        record = cls._get_record(pet_id=pet_id, asset_type=normalized_asset_type)
        item = cls._serialize_record(record=record, asset_type=normalized_asset_type)

        if item["generation_status"] != cls.REVIEWABLE_GENERATION_STATUS:
            raise EnrichmentReviewValidationError(
                "Only generated enrichment can be approved or rejected."
            )

        if normalized_action == "APPROVE" and item["is_stale"]:
            raise EnrichmentReviewValidationError(
                "This enrichment is stale. Refresh it before approving."
            )

        record.review_status = (
            record.ReviewStatus.APPROVED
            if normalized_action == "APPROVE"
            else record.ReviewStatus.REJECTED
        )
        record.reviewed_at = timezone.now()
        record.save(update_fields=["review_status", "reviewed_at", "updated_at"])

        return cls._serialize_record(record=record, asset_type=normalized_asset_type)

    @classmethod
    def _load_items(cls, *, asset_type: str | None) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        if asset_type in {None, cls.ASSET_TEXT}:
            for record in PetAIEnrichment.objects.select_related("pet", "pet__organization"):
                items.append(cls._serialize_record(record=record, asset_type=cls.ASSET_TEXT))
        if asset_type in {None, cls.ASSET_PHOTO}:
            for record in PetPhotoIntelligence.objects.select_related("pet", "pet__organization"):
                items.append(cls._serialize_record(record=record, asset_type=cls.ASSET_PHOTO))
        items.sort(key=cls._sort_key)
        return items

    @classmethod
    def _filter_items(
        cls,
        items: list[dict[str, Any]],
        *,
        review_status: str,
        generation_status: str,
        stale_only: bool,
    ) -> list[dict[str, Any]]:
        filtered = items
        if review_status:
            filtered = [item for item in filtered if item["review_status"] == review_status]
        if generation_status:
            filtered = [item for item in filtered if item["generation_status"] == generation_status]
        if stale_only:
            filtered = [item for item in filtered if item["is_stale"]]
        return filtered

    @classmethod
    def _build_summary(cls, items: list[dict[str, Any]]) -> dict[str, Any]:
        by_asset_type: dict[str, dict[str, int]] = defaultdict(
            lambda: {
                "total_count": 0,
                "pending_count": 0,
                "approved_count": 0,
                "rejected_count": 0,
                "failed_count": 0,
                "stale_count": 0,
            }
        )

        summary = {
            "total_count": len(items),
            "pending_count": 0,
            "approved_count": 0,
            "rejected_count": 0,
            "failed_count": 0,
            "stale_count": 0,
            "by_asset_type": {},
        }

        for item in items:
            asset_summary = by_asset_type[item["asset_type"]]
            asset_summary["total_count"] += 1
            if item["review_status"] == "PENDING":
                summary["pending_count"] += 1
                asset_summary["pending_count"] += 1
            elif item["review_status"] == "APPROVED":
                summary["approved_count"] += 1
                asset_summary["approved_count"] += 1
            elif item["review_status"] == "REJECTED":
                summary["rejected_count"] += 1
                asset_summary["rejected_count"] += 1

            if item["generation_status"] == "FAILED":
                summary["failed_count"] += 1
                asset_summary["failed_count"] += 1

            if item["is_stale"]:
                summary["stale_count"] += 1
                asset_summary["stale_count"] += 1

        summary["by_asset_type"] = dict(by_asset_type)
        return summary

    @classmethod
    def _serialize_record(cls, *, record, asset_type: str) -> dict[str, Any]:
        pet = record.pet
        organization = getattr(pet, "organization", None)
        if asset_type == cls.ASSET_TEXT:
            is_stale = PetAIEnrichmentService.needs_refresh(pet)
            return {
                "asset_type": cls.ASSET_TEXT,
                "pet_id": str(pet.pet_id),
                "pet_name": pet.name,
                "organization_name": organization.name if organization else "",
                "generation_status": record.generation_status,
                "review_status": record.review_status,
                "is_stale": is_stale,
                "generated_at": record.generated_at,
                "reviewed_at": record.reviewed_at,
                "updated_at": record.updated_at,
                "can_approve": (
                    record.generation_status == record.GenerationStatus.GENERATED
                    and record.review_status != record.ReviewStatus.APPROVED
                    and not is_stale
                ),
                "can_reject": (
                    record.generation_status == record.GenerationStatus.GENERATED
                    and record.review_status != record.ReviewStatus.REJECTED
                ),
                "preview": {
                    "summary": record.summary,
                    "fit_signals": record.fit_signals,
                },
                "error_message": record.error_message,
            }

        is_stale = PetPhotoIntelligenceService.needs_refresh(pet)
        return {
            "asset_type": cls.ASSET_PHOTO,
            "pet_id": str(pet.pet_id),
            "pet_name": pet.name,
            "organization_name": organization.name if organization else "",
            "generation_status": record.generation_status,
            "review_status": record.review_status,
            "is_stale": is_stale,
            "generated_at": record.generated_at,
            "reviewed_at": record.reviewed_at,
            "updated_at": record.updated_at,
            "can_approve": (
                record.generation_status == record.GenerationStatus.GENERATED
                and record.review_status != record.ReviewStatus.APPROVED
                and not is_stale
            ),
            "can_reject": (
                record.generation_status == record.GenerationStatus.GENERATED
                and record.review_status != record.ReviewStatus.REJECTED
            ),
            "preview": {
                "image_count": record.image_count,
                "recommended_cover_index": record.recommended_cover_index,
                "photo_reviews": record.photo_reviews,
            },
            "error_message": record.error_message,
        }

    @classmethod
    def _get_record(cls, *, pet_id: str, asset_type: str):
        if asset_type == cls.ASSET_TEXT:
            record = (
                PetAIEnrichment.objects.select_related("pet", "pet__organization")
                .filter(pet_id=pet_id)
                .first()
            )
        else:
            record = (
                PetPhotoIntelligence.objects.select_related("pet", "pet__organization")
                .filter(pet_id=pet_id)
                .first()
            )
        if record is None:
            raise EnrichmentReviewNotFoundError("No enrichment record exists for that pet and asset type.")
        return record

    @classmethod
    def _normalize_asset_type(cls, asset_type: str | None) -> str | None:
        normalized = (asset_type or "").strip().upper()
        if not normalized:
            return None
        if normalized not in cls.VALID_ASSET_TYPES:
            raise EnrichmentReviewValidationError("Unsupported enrichment asset type.")
        return normalized

    @staticmethod
    def _sort_key(item: dict[str, Any]) -> tuple[int, float]:
        priority = 3
        if item["is_stale"]:
            priority = 0
        elif item["review_status"] == "PENDING":
            priority = 1
        elif item["generation_status"] == "FAILED":
            priority = 2

        timestamp = item.get("generated_at") or item.get("updated_at") or item.get("reviewed_at")
        ts_value = timestamp.timestamp() if timestamp else 0.0
        return (priority, -ts_value)
