from django.core.management.base import BaseCommand

from adoption.models import Organization, Pet
from adoption.services.field_normalizer_service import FieldNormalizerService


class Command(BaseCommand):
    help = "Normalize stored pet and organization fields for cleaner product presentation."

    def add_arguments(self, parser):
        parser.add_argument(
            "--source",
            type=str,
            default=None,
            help="Optional provider source filter (for example RESCUEGROUPS).",
        )

    def handle(self, *args, **options):
        source = (options.get("source") or "").upper() or None

        orgs = Organization.objects.order_by("created_at")
        pets = Pet.objects.select_related("provider_listing").order_by("created_at")
        if source:
            orgs = orgs.filter(source=source)
            pets = pets.filter(source=source)

        updated_orgs = 0
        updated_pets = 0
        updated_snapshots = 0

        for organization in orgs.iterator():
            normalized = FieldNormalizerService.normalize_organization_payload(
                {
                    "name": organization.name,
                    "location": organization.location,
                    "adoption_process": organization.adoption_process,
                    "meet_pets": organization.meet_pets,
                    "adoption_url": organization.adoption_url,
                }
            )

            update_fields = []
            for field in ["name", "location", "adoption_process", "meet_pets", "adoption_url"]:
                new_value = normalized.get(field) or ""
                old_value = getattr(organization, field) or ""
                if old_value != new_value:
                    setattr(organization, field, new_value)
                    update_fields.append(field)

            if update_fields:
                organization.save(update_fields=update_fields)
                updated_orgs += 1

        for pet in pets.iterator():
            normalized = FieldNormalizerService.normalize_pet_payload(
                {
                    "name": pet.name,
                    "breed_primary": pet.breed_primary,
                    "breed_secondary": pet.breed_secondary,
                    "raw_description": pet.raw_description,
                    "ai_description": pet.ai_description,
                    "apply_hint": pet.apply_hint,
                    "adoption_fee": pet.adoption_fee,
                    "adoption_requirements": pet.adoption_requirements,
                }
            )

            update_fields = []
            for field in [
                "name",
                "breed_primary",
                "breed_secondary",
                "raw_description",
                "apply_hint",
                "adoption_fee",
                "adoption_requirements",
            ]:
                new_value = normalized.get(field)
                old_value = getattr(pet, field)
                if old_value != new_value:
                    setattr(pet, field, new_value)
                    update_fields.append(field)

            if update_fields:
                pet.save(update_fields=update_fields)
                updated_pets += 1

            provider_listing = getattr(pet, "provider_listing", None)
            if provider_listing is not None:
                normalized_payload = dict(provider_listing.normalized_payload or {})
                changed = False
                for field in [
                    "name",
                    "breed_primary",
                    "breed_secondary",
                    "raw_description",
                    "apply_hint",
                    "adoption_fee",
                    "adoption_requirements",
                ]:
                    new_value = normalized.get(field)
                    if normalized_payload.get(field) != new_value:
                        normalized_payload[field] = new_value
                        changed = True

                if changed:
                    provider_listing.normalized_payload = normalized_payload
                    provider_listing.save(update_fields=["normalized_payload", "updated_at"])
                    updated_snapshots += 1

        self.stdout.write(
            self.style.SUCCESS(
                "Field normalization complete:\n"
                f"  updated_orgs={updated_orgs}\n"
                f"  updated_pets={updated_pets}\n"
                f"  updated_snapshots={updated_snapshots}\n"
            )
        )
