from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, Optional

from django.db.models import Count, Prefetch
from django.utils import timezone

from adoption.models import Pet, ProviderPetListing, ProviderPetListingEvent
from adoption.services.listing_quality_service import ListingQualityDecision


PROMOTION_PENDING_FLAG = "PROMOTION_PENDING_CONFIRMATION"


@dataclass(frozen=True)
class ListingTransitionResolution:
    listing_kind: str
    publish_state: str
    quality_flags: list[str]
    clean_eval_streak: int
    needs_review: bool
    transition_kind: Optional[str]
    transition_note: str = ""


class ListingReviewService:
    PROMOTION_CONFIRMATION_STREAK = 2

    @classmethod
    def upsert_listing_snapshot(
        cls,
        *,
        source: str,
        external_id: str,
        organization_source_org_id: str,
        pet_obj,
        decision: ListingQualityDecision,
        raw_payload: Dict,
        normalized_payload: Dict,
        decision_source: str,
    ) -> ProviderPetListing:
        existing = (
            ProviderPetListing.objects
            .filter(source=source, external_id=external_id)
            .first()
        )

        resolution = cls.resolve_transition(existing, decision)
        transition_kind = resolution.transition_kind
        transition_note = resolution.transition_note
        if existing is not None and transition_kind is None and not existing.events.exists():
            transition_kind = ProviderPetListingEvent.TransitionKind.INITIAL_CLASSIFICATION
            transition_note = "Transition history backfilled from the current listing state."
        first_seen_at = existing.first_seen_at if existing else None
        effective_raw_payload = raw_payload or (existing.raw_payload if existing else {}) or {}
        listing, _created = ProviderPetListing.objects.update_or_create(
            source=source,
            external_id=external_id,
            defaults={
                "organization_source_org_id": organization_source_org_id or "",
                "pet": pet_obj,
                "raw_payload": effective_raw_payload,
                "normalized_payload": normalized_payload or {},
                "listing_kind": resolution.listing_kind,
                "publish_state": resolution.publish_state,
                "quality_flags": resolution.quality_flags,
                "clean_eval_streak": resolution.clean_eval_streak,
                "needs_review": resolution.needs_review,
                "first_seen_at": first_seen_at or ProviderPetListing._meta.get_field("first_seen_at").default(),
                "last_seen_at": timezone.now(),
            },
        )

        if transition_kind:
            ProviderPetListingEvent.objects.create(
                listing=listing,
                decision_source=decision_source,
                transition_kind=transition_kind,
                from_publish_state=existing.publish_state if existing else "",
                to_publish_state=resolution.publish_state,
                from_listing_kind=existing.listing_kind if existing else "",
                to_listing_kind=resolution.listing_kind,
                quality_flags=resolution.quality_flags,
                note=transition_note,
            )

        return listing

    @classmethod
    def resolve_transition(
        cls,
        existing: Optional[ProviderPetListing],
        decision: ListingQualityDecision,
    ) -> ListingTransitionResolution:
        flags = cls._dedupe_flags(decision.quality_flags)

        if existing is None:
            return ListingTransitionResolution(
                listing_kind=decision.listing_kind,
                publish_state=decision.publish_state,
                quality_flags=flags,
                clean_eval_streak=1 if decision.publish_state == Pet.PublishState.PUBLISHED else 0,
                needs_review=decision.publish_state in {Pet.PublishState.HELD, Pet.PublishState.ALT_USAGE},
                transition_kind=ProviderPetListingEvent.TransitionKind.INITIAL_CLASSIFICATION,
                transition_note=cls._initial_note(decision),
            )

        previous_state = existing.publish_state
        previous_kind = existing.listing_kind

        if decision.publish_state == Pet.PublishState.PUBLISHED:
            if previous_state == Pet.PublishState.PUBLISHED:
                transition_kind = None
                transition_note = ""
                if previous_kind != decision.listing_kind:
                    transition_kind = ProviderPetListingEvent.TransitionKind.RECLASSIFIED
                    transition_note = "Published listing classification changed after a fresh ingest review."
                return ListingTransitionResolution(
                    listing_kind=decision.listing_kind,
                    publish_state=Pet.PublishState.PUBLISHED,
                    quality_flags=cls._strip_flag(flags, PROMOTION_PENDING_FLAG),
                    clean_eval_streak=max(existing.clean_eval_streak, 1) + 1,
                    needs_review=False,
                    transition_kind=transition_kind,
                    transition_note=transition_note,
                )

            if PROMOTION_PENDING_FLAG in existing.quality_flags:
                streak = existing.clean_eval_streak + 1
                if streak >= cls.PROMOTION_CONFIRMATION_STREAK:
                    return ListingTransitionResolution(
                        listing_kind=decision.listing_kind,
                        publish_state=Pet.PublishState.PUBLISHED,
                        quality_flags=cls._strip_flag(flags, PROMOTION_PENDING_FLAG),
                        clean_eval_streak=streak,
                        needs_review=False,
                        transition_kind=ProviderPetListingEvent.TransitionKind.PROMOTED,
                        transition_note="Listing stayed clean across repeated ingests and was auto-promoted.",
                    )

            if previous_kind in {Pet.ListingKind.FOSTER_APPEAL, Pet.ListingKind.ORG_PROMO} or previous_state == Pet.PublishState.ALT_USAGE:
                streak = existing.clean_eval_streak + 1
                if streak < cls.PROMOTION_CONFIRMATION_STREAK:
                    pending_flags = cls._dedupe_flags([*flags, PROMOTION_PENDING_FLAG])
                    return ListingTransitionResolution(
                        listing_kind=decision.listing_kind,
                        publish_state=Pet.PublishState.HELD,
                        quality_flags=pending_flags,
                        clean_eval_streak=streak,
                        needs_review=True,
                        transition_kind=ProviderPetListingEvent.TransitionKind.PENDING_PROMOTION,
                        transition_note=(
                            "Previously looked like foster or organization content. "
                            "Holding for one more clean ingest before auto-publishing."
                        ),
                    )

                return ListingTransitionResolution(
                    listing_kind=decision.listing_kind,
                    publish_state=Pet.PublishState.PUBLISHED,
                    quality_flags=cls._strip_flag(flags, PROMOTION_PENDING_FLAG),
                    clean_eval_streak=streak,
                    needs_review=False,
                    transition_kind=ProviderPetListingEvent.TransitionKind.PROMOTED,
                    transition_note="Listing stayed clean across repeated ingests and was auto-promoted.",
                )

            if previous_state != Pet.PublishState.PUBLISHED:
                return ListingTransitionResolution(
                    listing_kind=decision.listing_kind,
                    publish_state=Pet.PublishState.PUBLISHED,
                    quality_flags=cls._strip_flag(flags, PROMOTION_PENDING_FLAG),
                    clean_eval_streak=1,
                    needs_review=False,
                    transition_kind=ProviderPetListingEvent.TransitionKind.PROMOTED,
                    transition_note="Previously incomplete listing gained enough detail to publish automatically.",
                )

        if decision.publish_state == Pet.PublishState.HELD:
            transition_kind = None
            transition_note = ""
            if previous_state == Pet.PublishState.PUBLISHED:
                transition_kind = ProviderPetListingEvent.TransitionKind.DEMOTED
                transition_note = "Published listing regressed below Woofer's minimum quality bar and was held."
            elif previous_state != Pet.PublishState.HELD or previous_kind != decision.listing_kind or existing.quality_flags != flags:
                transition_kind = ProviderPetListingEvent.TransitionKind.RECLASSIFIED
                transition_note = "Listing remains out of feed while Woofer waits for stronger provider data."

            return ListingTransitionResolution(
                listing_kind=decision.listing_kind,
                publish_state=Pet.PublishState.HELD,
                quality_flags=cls._strip_flag(flags, PROMOTION_PENDING_FLAG),
                clean_eval_streak=0,
                needs_review=True,
                transition_kind=transition_kind,
                transition_note=transition_note,
            )

        if decision.publish_state == Pet.PublishState.ALT_USAGE:
            transition_kind = None
            transition_note = ""
            if previous_state == Pet.PublishState.PUBLISHED:
                transition_kind = ProviderPetListingEvent.TransitionKind.DEMOTED
                transition_note = "Published listing now reads like foster or organization content and moved out of the feed."
            elif previous_state != Pet.PublishState.ALT_USAGE or previous_kind != decision.listing_kind or existing.quality_flags != flags:
                transition_kind = ProviderPetListingEvent.TransitionKind.RECLASSIFIED
                transition_note = "Listing is being stored for alternate rescue-facing usage instead of the adoption feed."

            return ListingTransitionResolution(
                listing_kind=decision.listing_kind,
                publish_state=Pet.PublishState.ALT_USAGE,
                quality_flags=cls._strip_flag(flags, PROMOTION_PENDING_FLAG),
                clean_eval_streak=0,
                needs_review=True,
                transition_kind=transition_kind,
                transition_note=transition_note,
            )

        transition_kind = None
        if previous_state != decision.publish_state or previous_kind != decision.listing_kind:
            transition_kind = ProviderPetListingEvent.TransitionKind.DEMOTED

        return ListingTransitionResolution(
            listing_kind=decision.listing_kind,
            publish_state=decision.publish_state,
            quality_flags=cls._strip_flag(flags, PROMOTION_PENDING_FLAG),
            clean_eval_streak=0,
            needs_review=False,
            transition_kind=transition_kind,
            transition_note="Provider marked this listing inactive.",
        )

    @classmethod
    def build_dashboard(
        cls,
        *,
        source: Optional[str] = None,
        publish_state: Optional[str] = None,
        listing_kind: Optional[str] = None,
        limit: int = 25,
    ) -> dict:
        base_qs = ProviderPetListing.objects.select_related("pet", "pet__organization").order_by("-updated_at")
        if source:
            base_qs = base_qs.filter(source=source.upper())

        summary_qs = base_qs
        items_qs = base_qs

        if publish_state:
            items_qs = items_qs.filter(publish_state=publish_state)
        if listing_kind:
            items_qs = items_qs.filter(listing_kind=listing_kind)

        items_qs = items_qs.prefetch_related(
            Prefetch(
                "events",
                queryset=ProviderPetListingEvent.objects.order_by("-created_at"),
                to_attr="review_events",
            )
        )

        by_state = {
            row["publish_state"]: row["count"]
            for row in summary_qs.values("publish_state").annotate(count=Count("listing_id"))
        }
        by_kind = {
            row["listing_kind"]: row["count"]
            for row in summary_qs.values("listing_kind").annotate(count=Count("listing_id"))
        }
        pending_promotion_count = summary_qs.filter(quality_flags__contains=[PROMOTION_PENDING_FLAG]).count()
        needs_review_count = summary_qs.filter(needs_review=True).count()

        items = [cls._serialize_listing(listing) for listing in items_qs[:limit]]

        event_qs = ProviderPetListingEvent.objects.select_related("listing").order_by("-created_at")
        if source:
            event_qs = event_qs.filter(listing__source=source.upper())
        recent_events = [cls._serialize_event(event) for event in event_qs[:8]]

        return {
            "summary": {
                "total_count": summary_qs.count(),
                "needs_review_count": needs_review_count,
                "pending_promotion_count": pending_promotion_count,
                "by_state": by_state,
                "by_kind": by_kind,
            },
            "filters": {
                "source": source.upper() if source else "",
                "publish_state": publish_state or "",
                "listing_kind": listing_kind or "",
                "limit": limit,
            },
            "items": items,
            "recent_events": recent_events,
        }

    @staticmethod
    def _serialize_listing(listing: ProviderPetListing) -> dict:
        payload = listing.normalized_payload or {}
        pet = listing.pet
        organization = getattr(pet, "organization", None) if pet else None
        events = getattr(listing, "review_events", [])
        latest_event = events[0] if events else None
        photos = payload.get("photos") or []
        raw_description = payload.get("raw_description") or ""

        return {
            "listing_id": str(listing.listing_id),
            "source": listing.source,
            "external_id": listing.external_id,
            "pet_id": str(pet.pet_id) if pet else None,
            "pet_name": (pet.name if pet else payload.get("name")) or listing.external_id,
            "organization_name": organization.name if organization else None,
            "organization_location": organization.location if organization else None,
            "publish_state": listing.publish_state,
            "listing_kind": listing.listing_kind,
            "quality_flags": listing.quality_flags,
            "needs_review": listing.needs_review,
            "clean_eval_streak": listing.clean_eval_streak,
            "photo_count": len(photos),
            "has_description": bool(str(raw_description).strip()),
            "last_seen_at": listing.last_seen_at,
            "updated_at": listing.updated_at,
            "latest_transition": ListingReviewService._serialize_event(latest_event) if latest_event else None,
        }

    @staticmethod
    def _serialize_event(event: Optional[ProviderPetListingEvent]) -> Optional[dict]:
        if event is None:
            return None
        return {
            "event_id": str(event.event_id),
            "source": event.listing.source,
            "external_id": event.listing.external_id,
            "transition_kind": event.transition_kind,
            "decision_source": event.decision_source,
            "from_publish_state": event.from_publish_state,
            "to_publish_state": event.to_publish_state,
            "from_listing_kind": event.from_listing_kind,
            "to_listing_kind": event.to_listing_kind,
            "quality_flags": event.quality_flags,
            "note": event.note,
            "created_at": event.created_at,
        }

    @staticmethod
    def _initial_note(decision: ListingQualityDecision) -> str:
        if decision.publish_state == Pet.PublishState.PUBLISHED:
            return "Initial ingest classified this listing as feed-ready."
        if decision.publish_state == Pet.PublishState.ALT_USAGE:
            return "Initial ingest classified this listing for alternate rescue-side usage."
        if decision.publish_state == Pet.PublishState.HELD:
            return "Initial ingest held this listing until stronger provider data arrives."
        return "Initial ingest stored this listing as inactive."

    @staticmethod
    def _strip_flag(flags: Iterable[str], flag: str) -> list[str]:
        return [item for item in flags if item != flag]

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
