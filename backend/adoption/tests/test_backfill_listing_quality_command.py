from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from adoption.models import Organization, Pet, ProviderPetListing, ProviderPetListingEvent


class BackfillListingQualityCommandTests(TestCase):
    def test_backfill_classifies_existing_pet_and_creates_snapshot(self):
        org = Organization.objects.create(
            source="TEST",
            source_org_id="org1",
            name="Test Org",
            location="LA",
            is_active=True,
        )
        pet = Pet.objects.create(
            source="TEST",
            external_id="legacy-1",
            organization=org,
            name="X",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now(),
            photos=[],
            raw_description="",
            temperament_tags=[],
        )

        call_command("backfill_listing_quality")

        pet.refresh_from_db()
        self.assertEqual(pet.publish_state, Pet.PublishState.HELD)
        self.assertEqual(pet.listing_kind, Pet.ListingKind.INCOMPLETE)

        listing = ProviderPetListing.objects.get(source="TEST", external_id="legacy-1")
        self.assertEqual(listing.pet_id, pet.pet_id)
        self.assertEqual(listing.publish_state, Pet.PublishState.HELD)
        self.assertEqual(listing.events.count(), 1)
        self.assertEqual(
            listing.events.order_by("-created_at").first().decision_source,
            ProviderPetListingEvent.DecisionSource.BACKFILL,
        )
