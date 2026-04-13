import json
from django.test import TestCase
from django.utils import timezone

from adoption.models import Pet
from adoption.services.description_sanitizer_service import DescriptionSanitizerService
from adoption.services.ingestion_service import IngestionService
from adoption.services.pet_enrichment_service import PetEnrichmentService


class IngestionEnrichmentTests(TestCase):
    def test_ingest_enriches_ai_description_when_missing(self):
        now = timezone.now()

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

        raw_desc = "Sweet, gentle dog who loves people and enjoys calm walks. Good with kids."
        expected = PetEnrichmentService.generate_fun_neutral_summary(raw_desc)
        self.assertTrue(expected)  # sanity, generator must return something

        pet_dicts = [
            {
                "source": "RESCUEGROUPS",
                "external_id": "P1",
                # this key must match what upsert_pet expects to link orgs
                "organization_source_org_id": "RG123",

                "name": "Bella",
                "species": "DOG",
                "age_group": "ADULT",
                "size": "M",
                "sex": "FEMALE",

                "photos": ["https://example.com/a.jpg"],
                "raw_description": raw_desc,

                # intentionally missing
                "ai_description": None,

                "temperament_tags": [],
                "listed_at": now,
                "last_seen_at": now,
                "status": "ACTIVE",
            }
        ]

        result = IngestionService.ingest_canonical(org_dicts, pet_dicts)
        self.assertEqual(result.pets_created, 1)
        self.assertEqual(result.pets_skipped, 0)

        pet = Pet.objects.get(source="RESCUEGROUPS", external_id="P1")
        self.assertIsNotNone(pet.ai_description)
        self.assertNotEqual(pet.ai_description.strip(), "")
        self.assertEqual(pet.ai_description, expected)

    def test_ingest_sanitizes_raw_description_before_storing(self):
        now = timezone.now()
        org_dicts = [
            {
                "source": "RESCUEGROUPS",
                "source_org_id": "RG321",
                "name": "Test Org",
                "contact_email": "org@example.com",
                "location": "Los Angeles, CA",
                "is_active": True,
                "postal_code": "90012",
            }
        ]
        raw_desc = "<p>Mabelâ€™s favorite toy&nbsp;is a ball.</p><ul><li>Great with kids</li></ul>"
        cleaned_desc = DescriptionSanitizerService.sanitize_description(raw_desc)

        pet_dicts = [
            {
                "source": "RESCUEGROUPS",
                "external_id": "P2",
                "organization_source_org_id": "RG321",
                "name": "Mabel",
                "species": "DOG",
                "age_group": "ADULT",
                "size": "M",
                "sex": "FEMALE",
                "photos": ["https://example.com/a.jpg"],
                "raw_description": raw_desc,
                "listed_at": now,
                "status": "ACTIVE",
            }
        ]

        IngestionService.ingest_canonical(org_dicts, pet_dicts)

        pet = Pet.objects.get(source="RESCUEGROUPS", external_id="P2")
        self.assertEqual(pet.raw_description, cleaned_desc)
        self.assertNotIn("&nbsp;", pet.raw_description)
        self.assertNotIn("<p>", pet.raw_description)

    def test_ingest_normalizes_name_and_removes_low_signal_description_lines(self):
        now = timezone.now()
        org_dicts = [
            {
                "source": "RESCUEGROUPS",
                "source_org_id": "RG654",
                "name": "Test Org",
                "contact_email": "org@example.com",
                "location": "Los Angeles, CA",
                "is_active": True,
                "postal_code": "90012",
            }
        ]
        raw_desc = (
            "MILLIE is a sweet senior who loves naps and short walks. "
            "Apply today to make Millie part of your family! "
            "If you are interested in Millie, please contact rescue@example.org."
        )

        pet_dicts = [
            {
                "source": "RESCUEGROUPS",
                "external_id": "P3",
                "organization_source_org_id": "RG654",
                "name": "MILLIE",
                "species": "DOG",
                "age_group": "SENIOR",
                "size": "M",
                "sex": "FEMALE",
                "photos": ["https://example.com/a.jpg"],
                "raw_description": raw_desc,
                "listed_at": now,
                "status": "ACTIVE",
            }
        ]

        IngestionService.ingest_canonical(org_dicts, pet_dicts)

        pet = Pet.objects.get(source="RESCUEGROUPS", external_id="P3")
        self.assertEqual(pet.name, "Millie")
        self.assertIn("MILLIE is a sweet senior", pet.raw_description)
        self.assertNotIn("Apply today", pet.raw_description)
        self.assertNotIn("rescue@example.org", pet.raw_description)
