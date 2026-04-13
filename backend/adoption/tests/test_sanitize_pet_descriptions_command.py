from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from adoption.models import Organization, Pet, ProviderPetListing
from adoption.services.pet_enrichment_service import PetEnrichmentService


class SanitizePetDescriptionsCommandTests(TestCase):
    def test_command_sanitizes_existing_pet_and_snapshot(self):
        org = Organization.objects.create(
            source="TEST",
            source_org_id="org1",
            name="Test Org",
            location="LA",
            is_active=True,
        )
        raw_description = "<p>Mabelâ€™s favorite toy&nbsp;is a ball.</p>"
        pet = Pet.objects.create(
            source="TEST",
            external_id="legacy-desc-1",
            organization=org,
            name="Mabel",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now(),
            photos=["https://example.com/mabel.jpg"],
            raw_description=raw_description,
            ai_description=PetEnrichmentService.generate_fun_neutral_summary(raw_description),
            temperament_tags=[],
        )
        ProviderPetListing.objects.create(
            source="TEST",
            external_id="legacy-desc-1",
            pet=pet,
            normalized_payload={"raw_description": raw_description},
            listing_kind=Pet.ListingKind.ADOPTABLE_PET,
            publish_state=Pet.PublishState.PUBLISHED,
            quality_flags=[],
            needs_review=False,
        )

        call_command("sanitize_pet_descriptions")

        pet.refresh_from_db()
        listing = ProviderPetListing.objects.get(source="TEST", external_id="legacy-desc-1")

        self.assertEqual(pet.raw_description, "Mabel's favorite toy is a ball.")
        self.assertNotIn("&nbsp;", pet.raw_description)
        self.assertEqual(listing.normalized_payload["raw_description"], "Mabel's favorite toy is a ball.")
