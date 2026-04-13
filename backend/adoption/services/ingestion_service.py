from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Dict, Iterable, Optional, Tuple, List
from django.db import transaction
from django.utils import timezone
from adoption.services.description_sanitizer_service import DescriptionSanitizerService
from adoption.services.field_normalizer_service import FieldNormalizerService
from adoption.services.media_hygiene_service import MediaHygieneService
from adoption.services.pet_enrichment_service import PetEnrichmentService
from adoption.services.listing_quality_service import ListingQualityDecision, ListingQualityService
from adoption.services.listing_review_service import ListingReviewService
from adoption.services.zip_geo_service import ZipGeoService
from adoption.models import Organization, Pet
from typing import Set

@dataclass(frozen=True)
class IngestResult:
    organizations_created: int
    organizations_updated: int
    pets_created: int
    pets_updated: int
    pets_skipped: int

    pets_seen_external_ids: Set[str]
    pets_published: int = 0
    pets_held: int = 0
    pets_alt_usage: int = 0
    
class IngestionService:
    """
    Provider-neutral DB ingestion:
    consumes canonical dicts produced by provider mappers.
    """

    @staticmethod
    def upsert_organization(org: Dict[str, Any]) -> Tuple[Organization, bool]:
        org = FieldNormalizerService.normalize_organization_payload(org)
        # Required keys
        source = org.get("source")
        source_org_id = org.get("source_org_id")
        if not source or not source_org_id:
            raise ValueError("Organization missing required keys: source, source_org_id")

        postal_code = (org.get("postal_code", "") or "").strip()

        # 1) Fetch existing first (so we can decide whether geo is allowed to change)
        existing = (
            Organization.objects
            .filter(source=source, source_org_id=source_org_id)
            .only("organization_id", "geo_source", "latitude", "longitude", "postal_code")
            .first()
        )

        existing_geo_source = (existing.geo_source or "") if existing else ""
        has_existing_geo = bool(existing and existing.latitude is not None and existing.longitude is not None)

        # 2) Base defaults (non-geo fields always safe to update)
        defaults: Dict[str, Any] = {
            "name": org.get("name") or (source_org_id or "Unknown Organization"),
            "contact_email": org.get("contact_email"),
            "location": org.get("location") or "Unknown",
            "postal_code": postal_code,
            "adoption_process": org.get("adoption_process", "") or "",
            "adoption_url": org.get("adoption_url", "") or "",
            "meet_pets": org.get("meet_pets", "") or "",
            "is_common_application_accepted": bool(org.get("is_common_application_accepted", False)),
            "is_active": bool(org.get("is_active", True)),
        }

        # 3) Geo policy:
        # - If existing geo_source is non-empty and not ZIP, do NOT overwrite.
        # - Else, we may set/refresh ZIP geo if we have a match.
        allow_zip_geo = (existing is None) or (existing_geo_source in ("", "ZIP"))

        if allow_zip_geo and postal_code:
            z = ZipGeoService.normalize_zip(postal_code)
            if z:
                hit = ZipGeoService.lookup(z)
                if hit:
                    defaults.update(
                        {
                            "latitude": hit.lat,
                            "longitude": hit.lon,
                            "geo_source": "ZIP",
                            "geo_updated_at": timezone.now(),
                        }
                    )
                else:
                    # If we have no geo and no match, leave geo fields untouched.
                    # (Do NOT null them out.)
                    pass

        obj, created = Organization.objects.update_or_create(
            source=source,
            source_org_id=source_org_id,
            defaults=defaults,
        )
        return obj, created

    
    @staticmethod
    def upsert_pet(pet: Dict[str, Any]) -> Tuple[Optional[Pet], bool, bool]:
        """
        Returns: (pet_or_none, created?, skipped?)
        Skipped when required keys or org link is missing.
        """
        pet = IngestionService._sanitize_pet_payload(pet)
        source = pet.get("source")
        external_id = pet.get("external_id")
        org_source_org_id = pet.get("organization_source_org_id")
        decision = ListingQualityService.evaluate_canonical_pet(pet)
        provider_raw_payload = pet.get("provider_raw_payload") if isinstance(pet.get("provider_raw_payload"), dict) else {}
        normalized_payload = IngestionService._normalized_listing_payload(pet)

        if not source or not external_id:
            return None, False, True
        if not org_source_org_id:
            IngestionService._upsert_provider_listing_snapshot(
                source=source,
                external_id=str(external_id),
                organization_source_org_id="",
                pet_obj=None,
                decision=IngestionService._held_decision_with_flag(decision, "MISSING_ORGANIZATION_LINK"),
                raw_payload=provider_raw_payload,
                normalized_payload=normalized_payload,
            )
            return None, False, True

        try:
            org = Organization.objects.get(source=source, source_org_id=org_source_org_id)
        except Organization.DoesNotExist:
            IngestionService._upsert_provider_listing_snapshot(
                source=source,
                external_id=str(external_id),
                organization_source_org_id=str(org_source_org_id),
                pet_obj=None,
                decision=IngestionService._held_decision_with_flag(decision, "UNKNOWN_ORGANIZATION"),
                raw_payload=provider_raw_payload,
                normalized_payload=normalized_payload,
            )
            return None, False, True

        incoming_listed_at = pet.get("listed_at")

        # Preserve listed_at once set (fairness long-stay must not reset on re-sync)
        existing = (
            Pet.objects.filter(source=source, external_id=str(external_id))
            .only("listed_at")
            .first()
        )
        if existing and existing.listed_at:
            listed_at = existing.listed_at
        else:
            listed_at = incoming_listed_at or timezone.now()

        # Descriptions (raw + AI) 
        raw_desc = pet.get("raw_description") or ""
        ai_desc = pet.get("ai_description")
        raw_photos = pet.get("photos") or []
        photos = [u.strip() for u in raw_photos if isinstance(u, str) and u.strip()]

        defaults = {
            "organization": org,
            "name": pet.get("name") or "Unknown",
            "species": pet.get("species") or "DOG",
            "age_group": pet.get("age_group"),
            "size": pet.get("size"),
            "sex": pet.get("sex"),
            "breed_primary": pet.get("breed_primary"),
            "breed_secondary": pet.get("breed_secondary"),
            "is_mixed": bool(pet.get("is_mixed", False)),
            "photos": photos,
            "raw_description": raw_desc,
            "listed_at": listed_at,
            "status": pet.get("status") or "ACTIVE",
            "apply_url": pet.get("apply_url", "") or "",
            "apply_hint": pet.get("apply_hint", "") or "",
            "adoption_fee": pet.get("adoption_fee", "") or "",
            "adoption_requirements": pet.get("adoption_requirements") or [],
            "listing_kind": decision.listing_kind,
            "publish_state": decision.publish_state,
            "quality_flags": decision.quality_flags,
            "quality_checked_at": timezone.now(),
        }

        # If upstream provides ai_description, keep it, otherwise generate from raw_description
        if ai_desc:
            defaults["ai_description"] = ai_desc
        else:
            generated = PetEnrichmentService.generate_fun_neutral_summary(raw_desc)
            if generated:
                defaults["ai_description"] = generated

        obj, created = Pet.objects.update_or_create(
            source=source,
            external_id=str(external_id),
            defaults=defaults,
        )
        IngestionService._upsert_provider_listing_snapshot(
            source=source,
            external_id=str(external_id),
            organization_source_org_id=str(org_source_org_id),
            pet_obj=obj,
            decision=decision,
            raw_payload=provider_raw_payload,
            normalized_payload=normalized_payload,
        )
        return obj, created, False

    @staticmethod
    @transaction.atomic
    def ingest_canonical(org_dicts: Iterable[Dict[str, Any]],pet_dicts: Iterable[Dict[str, Any]],
) -> IngestResult:
        org_created = org_updated = 0
        pet_created = pet_updated = pet_skipped = 0
        pet_published = pet_held = pet_alt_usage = 0

        pets_seen: Set[str] = set()
        touched_pets: List["Pet"] = []  # pets created/updated this run (non skipped)

        for org in org_dicts:
            o, created = IngestionService.upsert_organization(org)
            if created:
                org_created += 1
            else:
                org_updated += 1

        for pet in pet_dicts:
            external_id = pet.get("external_id")
            if external_id:
                pets_seen.add(str(external_id))

            p, created, skipped = IngestionService.upsert_pet(pet)
            if skipped:
                pet_skipped += 1
                continue

            touched_pets.append(p)

            if created:
                pet_created += 1
            else:
                pet_updated += 1

            if p.publish_state == Pet.PublishState.PUBLISHED:
                pet_published += 1
            elif p.publish_state == Pet.PublishState.HELD:
                pet_held += 1
            elif p.publish_state == Pet.PublishState.ALT_USAGE:
                pet_alt_usage += 1

        # Enrich only pets touched in this ingestion run
        # Non blocking behavior is handled inside PetEnrichmentService
        PetEnrichmentService.enrich_missing_ai_descriptions(touched_pets)

        return IngestResult(
            organizations_created=org_created,
            organizations_updated=org_updated,
            pets_created=pet_created,
            pets_updated=pet_updated,
            pets_skipped=pet_skipped,
            pets_seen_external_ids=pets_seen,
            pets_published=pet_published,
            pets_held=pet_held,
            pets_alt_usage=pet_alt_usage,
        )

    @staticmethod
    def _sanitize_pet_payload(pet: Dict[str, Any]) -> Dict[str, Any]:
        sanitized = dict(pet or {})
        sanitized["name"] = DescriptionSanitizerService.sanitize_description(sanitized.get("name") or "").strip() or "Unknown"
        sanitized["raw_description"] = DescriptionSanitizerService.sanitize_description(sanitized.get("raw_description") or "")
        sanitized["photos"] = MediaHygieneService.clean_photo_urls(sanitized.get("photos") or [])

        ai_description = DescriptionSanitizerService.sanitize_description(sanitized.get("ai_description") or "")
        sanitized["ai_description"] = ai_description or None

        apply_hint = DescriptionSanitizerService.sanitize_description(sanitized.get("apply_hint") or "")
        sanitized["apply_hint"] = apply_hint or ""
        return FieldNormalizerService.normalize_pet_payload(sanitized)

    @staticmethod
    def _normalized_listing_payload(pet: Dict[str, Any]) -> Dict[str, Any]:
        normalized: Dict[str, Any] = {}
        for key, value in pet.items():
            if key == "provider_raw_payload":
                continue
            if hasattr(value, "isoformat"):
                normalized[key] = value.isoformat()
            else:
                normalized[key] = value
        return normalized

    @staticmethod
    def _held_decision_with_flag(decision: ListingQualityDecision, flag: str) -> ListingQualityDecision:
        flags = [*decision.quality_flags, flag]
        if decision.publish_state in (Pet.PublishState.ALT_USAGE, Pet.PublishState.INACTIVE):
            return ListingQualityDecision(
                listing_kind=decision.listing_kind,
                publish_state=decision.publish_state,
                quality_flags=flags,
            )

        return ListingQualityDecision(
            listing_kind=Pet.ListingKind.INCOMPLETE,
            publish_state=Pet.PublishState.HELD,
            quality_flags=flags,
        )

    @staticmethod
    def _upsert_provider_listing_snapshot(
        *,
        source: str,
        external_id: str,
        organization_source_org_id: str,
        pet_obj: Optional[Pet],
        decision: ListingQualityDecision,
        raw_payload: Dict[str, Any],
        normalized_payload: Dict[str, Any],
        decision_source: str = "INGEST",
    ) -> None:
        ListingReviewService.upsert_listing_snapshot(
            source=source,
            external_id=external_id,
            organization_source_org_id=organization_source_org_id,
            pet_obj=pet_obj,
            decision=decision,
            raw_payload=raw_payload,
            normalized_payload=normalized_payload,
            decision_source=decision_source,
        )
   


