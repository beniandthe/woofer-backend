from django.core.management.base import BaseCommand, CommandError

from adoption.models import Pet
from adoption.services.pet_photo_intelligence_service import (
    PetPhotoIntelligenceDisabledError,
    PetPhotoIntelligenceService,
)


class Command(BaseCommand):
    help = (
        "Generate canonical AI photo intelligence for published pets with usable photos. "
        "Generated records stay pending review by default."
    )

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=25)
        parser.add_argument("--pet-id", type=str, default="")
        parser.add_argument("--force", action="store_true")
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--approve", action="store_true")

    def handle(self, *args, **options):
        limit = int(options["limit"])
        pet_id = (options.get("pet_id") or "").strip()
        force = bool(options["force"])
        dry_run = bool(options["dry_run"])
        approve = bool(options["approve"])

        if approve and dry_run:
            raise CommandError("--approve cannot be combined with --dry-run.")

        qs = (
            Pet.objects.publicly_visible()
            .with_card_context()
            .select_related("photo_intelligence")
            .exclude(photos=[])
            .order_by("-listed_at", "-pet_id")
        )
        if pet_id:
            qs = qs.filter(pet_id=pet_id)

        pets = list(qs[:limit])
        processed = 0
        generated = 0
        skipped = 0
        failed = 0

        for pet in pets:
            processed += 1
            try:
                _, changed = PetPhotoIntelligenceService.analyze_pet(
                    pet,
                    force=force,
                    auto_approve=approve,
                    dry_run=dry_run,
                )
                if changed:
                    generated += 1
                else:
                    skipped += 1
            except PetPhotoIntelligenceDisabledError as exc:
                raise CommandError(str(exc)) from exc
            except Exception as exc:
                failed += 1
                PetPhotoIntelligenceService.record_failure(
                    pet,
                    error_message=str(exc),
                    snapshot=PetPhotoIntelligenceService.build_snapshot(pet),
                    source_hash=PetPhotoIntelligenceService.source_hash_for_pet(pet),
                )

        self.stdout.write(
            self.style.SUCCESS(
                "Pet photo intelligence complete: "
                f"processed={processed} generated={generated} skipped={skipped} failed={failed} "
                f"dry_run={dry_run} approved={approve}"
            )
        )
