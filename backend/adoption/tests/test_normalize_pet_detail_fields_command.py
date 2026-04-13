from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from adoption.models import Organization, Pet, ProviderPetListing


class NormalizePetDetailFieldsCommandTests(TestCase):
    def test_command_normalizes_existing_pet_org_and_snapshot_fields(self):
        organization = Organization.objects.create(
            source="TEST",
            source_org_id="org1",
            name="TEST RESCUE",
            location="  Seattle,   WA ",
            adoption_process="Submit the form. Apply today!",
            is_active=True,
        )
        pet = Pet.objects.create(
            source="TEST",
            external_id="legacy-pet-1",
            organization=organization,
            name="MILLIE",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now(),
            photos=["https://example.com/millie.jpg"],
            raw_description=(
                "Millie is calm and affectionate. "
                "If you are interested in Millie, please contact rescue@example.org."
            ),
            ai_description="Calm and affectionate.",
            breed_primary="GERMAN SHEPHERD",
            adoption_fee="225",
            adoption_requirements=["  requires a yard  ", "Requires a yard"],
            temperament_tags=[],
        )
        ProviderPetListing.objects.create(
            source="TEST",
            external_id="legacy-pet-1",
            pet=pet,
            normalized_payload={
                "name": "MILLIE",
                "breed_primary": "GERMAN SHEPHERD",
                "raw_description": pet.raw_description,
                "apply_hint": "",
                "adoption_fee": "225",
                "adoption_requirements": ["  requires a yard  ", "Requires a yard"],
            },
            listing_kind=Pet.ListingKind.ADOPTABLE_PET,
            publish_state=Pet.PublishState.PUBLISHED,
            quality_flags=[],
            needs_review=False,
        )

        call_command("normalize_pet_detail_fields")

        pet.refresh_from_db()
        organization.refresh_from_db()
        listing = ProviderPetListing.objects.get(source="TEST", external_id="legacy-pet-1")

        self.assertEqual(organization.name, "TEST RESCUE")
        self.assertEqual(organization.location, "Seattle, WA")
        self.assertEqual(organization.adoption_process, "Submit the form. Apply today!")

        self.assertEqual(pet.name, "Millie")
        self.assertEqual(pet.breed_primary, "German Shepherd")
        self.assertEqual(pet.adoption_fee, "$225")
        self.assertEqual(pet.adoption_requirements, ["Requires a yard"])
        self.assertNotIn("rescue@example.org", pet.raw_description)
        self.assertEqual(listing.normalized_payload["name"], "Millie")
        self.assertEqual(listing.normalized_payload["adoption_fee"], "$225")
