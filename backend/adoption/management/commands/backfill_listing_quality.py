from django.core.management.base import BaseCommand
from django.utils import timezone

from adoption.models import Pet
from adoption.services.ingestion_service import IngestionService
from adoption.services.listing_quality_service import ListingQualityService


class Command(BaseCommand):
    help = "Re-evaluate existing pet listings for publishability and persist listing quality state."

    def add_arguments(self, parser):
        parser.add_argument(
            "--source",
            type=str,
            default=None,
            help="Optional provider source filter (for example RESCUEGROUPS).",
        )

    def handle(self, *args, **options):
        qs = Pet.objects.select_related("organization").order_by("created_at")
        source = options.get("source")
        if source:
            qs = qs.filter(source=source.upper())

        updated = published = held = alt_usage = inactive = 0
        now = timezone.now()

        for pet in qs.iterator():
            decision = ListingQualityService.evaluate_pet_model(pet)

            changed_fields = []
            if pet.listing_kind != decision.listing_kind:
                pet.listing_kind = decision.listing_kind
                changed_fields.append("listing_kind")
            if pet.publish_state != decision.publish_state:
                pet.publish_state = decision.publish_state
                changed_fields.append("publish_state")
            if pet.quality_flags != decision.quality_flags:
                pet.quality_flags = decision.quality_flags
                changed_fields.append("quality_flags")
            pet.quality_checked_at = now
            changed_fields.append("quality_checked_at")

            pet.save(update_fields=changed_fields)
            updated += 1

            if decision.publish_state == Pet.PublishState.PUBLISHED:
                published += 1
            elif decision.publish_state == Pet.PublishState.HELD:
                held += 1
            elif decision.publish_state == Pet.PublishState.ALT_USAGE:
                alt_usage += 1
            elif decision.publish_state == Pet.PublishState.INACTIVE:
                inactive += 1

            IngestionService._upsert_provider_listing_snapshot(
                source=pet.source,
                external_id=pet.external_id,
                organization_source_org_id=pet.organization.source_org_id if pet.organization_id else "",
                pet_obj=pet,
                decision=decision,
                raw_payload={},
                normalized_payload={
                    "source": pet.source,
                    "external_id": pet.external_id,
                    "organization_source_org_id": pet.organization.source_org_id if pet.organization_id else "",
                    "name": pet.name,
                    "species": pet.species,
                    "age_group": pet.age_group,
                    "size": pet.size,
                    "sex": pet.sex,
                    "breed_primary": pet.breed_primary,
                    "breed_secondary": pet.breed_secondary,
                    "photos": pet.photos or [],
                    "raw_description": pet.raw_description or "",
                    "status": pet.status,
                    "apply_url": pet.apply_url or "",
                    "apply_hint": pet.apply_hint or "",
                    "adoption_fee": pet.adoption_fee or "",
                    "adoption_requirements": pet.adoption_requirements or [],
                    "listed_at": pet.listed_at.isoformat() if pet.listed_at else None,
                },
                decision_source="BACKFILL",
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Listing quality backfill complete:\n"
                f"  updated={updated}\n"
                f"  published={published}\n"
                f"  held={held}\n"
                f"  alt_usage={alt_usage}\n"
                f"  inactive={inactive}\n"
            )
        )
