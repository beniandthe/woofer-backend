from __future__ import annotations

from adoption.models import PetPhotoIntelligence
from adoption.services.media_hygiene_service import MediaHygieneService
from adoption.services.pet_photo_intelligence_service import PetPhotoIntelligenceService


class PetPhotoIntelligencePublicService:
    @staticmethod
    def approved_intelligence_for_pet(pet):
        intelligence = getattr(pet, "photo_intelligence", None)
        if intelligence is None:
            return None

        if intelligence.generation_status != PetPhotoIntelligence.GenerationStatus.GENERATED:
            return None

        if intelligence.review_status != PetPhotoIntelligence.ReviewStatus.APPROVED:
            return None

        if PetPhotoIntelligenceService.needs_refresh(pet):
            return None

        return intelligence

    @classmethod
    def cover_photo_url_for_pet(cls, pet) -> str:
        intelligence = cls.approved_intelligence_for_pet(pet)
        if intelligence is None or intelligence.recommended_cover_index is None:
            return ""

        review_map = {
            int(review["index"]): str(review["url"])
            for review in intelligence.photo_reviews or []
            if isinstance(review, dict) and "index" in review and "url" in review
        }
        cover_url = review_map.get(intelligence.recommended_cover_index, "")
        if not cover_url:
            return ""

        cleaned = MediaHygieneService.clean_photo_urls(getattr(pet, "photos", []) or [])
        if cover_url not in cleaned:
            return ""

        return cover_url

    @classmethod
    def ordered_photos_for_pet(cls, pet) -> list[str]:
        cleaned = MediaHygieneService.clean_photo_urls(getattr(pet, "photos", []) or [])
        cover_url = cls.cover_photo_url_for_pet(pet)
        if not cover_url:
            return cleaned

        return [cover_url, *[url for url in cleaned if url != cover_url]]
