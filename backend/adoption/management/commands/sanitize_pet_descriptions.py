from django.core.management.base import BaseCommand

from adoption.models import Pet
from adoption.services.description_sanitizer_service import DescriptionSanitizerService
from adoption.services.pet_enrichment_service import PetEnrichmentService


class Command(BaseCommand):
    help = "Sanitize stored pet descriptions and refresh generated AI summaries when they were derived from older messy text."

    def add_arguments(self, parser):
        parser.add_argument(
            "--source",
            type=str,
            default=None,
            help="Optional provider source filter (for example RESCUEGROUPS).",
        )

    def handle(self, *args, **options):
        qs = Pet.objects.select_related("provider_listing").order_by("created_at")
        source = options.get("source")
        if source:
            qs = qs.filter(source=source.upper())

        updated_pets = 0
        updated_summaries = 0
        updated_snapshots = 0

        for pet in qs.iterator():
            original_raw = pet.raw_description or ""
            cleaned_raw = DescriptionSanitizerService.sanitize_description(original_raw)
            generated_before = PetEnrichmentService.generate_fun_neutral_summary(original_raw)
            generated_after = PetEnrichmentService.generate_fun_neutral_summary(cleaned_raw)

            update_fields = []
            if pet.raw_description != cleaned_raw:
                pet.raw_description = cleaned_raw
                update_fields.append("raw_description")

            current_ai = (pet.ai_description or "").strip()
            if not current_ai or current_ai == (generated_before or "").strip():
                replacement_ai = generated_after or None
                if pet.ai_description != replacement_ai:
                    pet.ai_description = replacement_ai
                    update_fields.append("ai_description")
                    updated_summaries += 1

            if update_fields:
                pet.save(update_fields=update_fields)
                updated_pets += 1

            provider_listing = getattr(pet, "provider_listing", None)
            if provider_listing is not None:
                normalized_payload = dict(provider_listing.normalized_payload or {})
                if normalized_payload.get("raw_description") != cleaned_raw:
                    normalized_payload["raw_description"] = cleaned_raw
                    provider_listing.normalized_payload = normalized_payload
                    provider_listing.save(update_fields=["normalized_payload", "updated_at"])
                    updated_snapshots += 1

        self.stdout.write(
            self.style.SUCCESS(
                "Description sanitization complete:\n"
                f"  updated_pets={updated_pets}\n"
                f"  updated_summaries={updated_summaries}\n"
                f"  updated_snapshots={updated_snapshots}\n"
            )
        )
