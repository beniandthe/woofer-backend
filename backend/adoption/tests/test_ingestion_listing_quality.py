from django.test import TestCase
from django.utils import timezone

from adoption.models import Pet, ProviderPetListing
from adoption.services.ingestion_service import IngestionService


class IngestionListingQualityTests(TestCase):
    def test_ingest_holds_incomplete_listing_and_persists_snapshot(self):
        result = IngestionService.ingest_canonical(
            [
                {
                    "source": "RESCUEGROUPS",
                    "source_org_id": "RG123",
                    "name": "Test Org",
                    "contact_email": "org@example.com",
                    "location": "Los Angeles, CA",
                    "is_active": True,
                    "postal_code": "90012",
                }
            ],
            [
                {
                    "source": "RESCUEGROUPS",
                    "external_id": "P1",
                    "organization_source_org_id": "RG123",
                    "name": "F",
                    "species": "DOG",
                    "photos": [],
                    "raw_description": "",
                    "listed_at": timezone.now(),
                    "status": "ACTIVE",
                    "provider_raw_payload": {"id": "P1"},
                }
            ],
        )

        self.assertEqual(result.pets_created, 1)
        self.assertEqual(result.pets_held, 1)

        pet = Pet.objects.get(source="RESCUEGROUPS", external_id="P1")
        self.assertEqual(pet.publish_state, Pet.PublishState.HELD)
        self.assertEqual(pet.listing_kind, Pet.ListingKind.INCOMPLETE)
        self.assertIn("NO_PHOTOS", pet.quality_flags)

        listing = ProviderPetListing.objects.get(source="RESCUEGROUPS", external_id="P1")
        self.assertEqual(listing.pet_id, pet.pet_id)
        self.assertEqual(listing.publish_state, Pet.PublishState.HELD)
        self.assertEqual(listing.raw_payload, {"id": "P1"})

    def test_reingest_promotes_listing_when_provider_data_improves(self):
        org_dicts = [
            {
                "source": "RESCUEGROUPS",
                "source_org_id": "RG123",
                "name": "Test Org",
                "contact_email": "org@example.com",
                "location": "Los Angeles, CA",
                "is_active": True,
                "postal_code": "90012",
            }
        ]

        IngestionService.ingest_canonical(
            org_dicts,
            [
                {
                    "source": "RESCUEGROUPS",
                    "external_id": "P2",
                    "organization_source_org_id": "RG123",
                    "name": "Mystery",
                    "species": "DOG",
                    "photos": [],
                    "raw_description": "",
                    "listed_at": timezone.now(),
                    "status": "ACTIVE",
                    "provider_raw_payload": {"id": "P2", "version": 1},
                }
            ],
        )

        result = IngestionService.ingest_canonical(
            org_dicts,
            [
                {
                    "source": "RESCUEGROUPS",
                    "external_id": "P2",
                    "organization_source_org_id": "RG123",
                    "name": "Mystery",
                    "species": "DOG",
                    "age_group": "ADULT",
                    "size": "M",
                    "sex": "FEMALE",
                    "breed_primary": "Shepherd",
                    "photos": ["https://example.com/p2.jpg"],
                    "raw_description": (
                        "Warm, social dog who loves people, settles well indoors, "
                        "and enjoys a steady daily routine with her adopter."
                    ),
                    "listed_at": timezone.now(),
                    "status": "ACTIVE",
                    "provider_raw_payload": {"id": "P2", "version": 2},
                }
            ],
        )

        self.assertEqual(result.pets_updated, 1)
        self.assertEqual(result.pets_published, 1)

        pet = Pet.objects.get(source="RESCUEGROUPS", external_id="P2")
        self.assertEqual(pet.publish_state, Pet.PublishState.PUBLISHED)
        self.assertEqual(pet.listing_kind, Pet.ListingKind.ADOPTABLE_PET)
        self.assertNotIn("NO_PHOTOS", pet.quality_flags)

        listing = ProviderPetListing.objects.get(source="RESCUEGROUPS", external_id="P2")
        self.assertEqual(listing.publish_state, Pet.PublishState.PUBLISHED)
        self.assertEqual(listing.raw_payload, {"id": "P2", "version": 2})

    def test_missing_org_link_is_skipped_but_stored_for_review(self):
        result = IngestionService.ingest_canonical(
            [],
            [
                {
                    "source": "RESCUEGROUPS",
                    "external_id": "P3",
                    "organization_source_org_id": "",
                    "name": "Orphaned Listing",
                    "species": "DOG",
                    "photos": ["https://example.com/p3.jpg"],
                    "raw_description": "Healthy, friendly dog awaiting an organization link.",
                    "listed_at": timezone.now(),
                    "status": "ACTIVE",
                    "provider_raw_payload": {"id": "P3"},
                }
            ],
        )

        self.assertEqual(result.pets_skipped, 1)
        self.assertFalse(Pet.objects.filter(source="RESCUEGROUPS", external_id="P3").exists())

        listing = ProviderPetListing.objects.get(source="RESCUEGROUPS", external_id="P3")
        self.assertIsNone(listing.pet)
        self.assertEqual(listing.publish_state, Pet.PublishState.HELD)
        self.assertIn("MISSING_ORGANIZATION_LINK", listing.quality_flags)
