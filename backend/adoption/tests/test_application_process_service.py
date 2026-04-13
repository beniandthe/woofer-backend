from django.test import TestCase
from django.utils import timezone

from adoption.models import Organization, Pet
from adoption.services.application_process_service import ApplicationProcessService


class ApplicationProcessServiceTests(TestCase):
    def test_build_for_pet_returns_default_process_when_provider_details_are_missing(self):
        organization = Organization.objects.create(
            source="TEST",
            source_org_id="org-default-process",
            name="Northwest Rescue",
            location="Seattle, WA",
            is_active=True,
        )
        pet = Pet.objects.create(
            source="TEST",
            external_id="pet-default-process",
            organization=organization,
            name="Mabel",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now(),
            photos=["https://example.com/mabel.jpg"],
            raw_description="Mabel is calm and affectionate.",
            ai_description="Calm and affectionate.",
            temperament_tags=[],
        )

        process = ApplicationProcessService.build_for_pet(pet)

        self.assertFalse(process["has_provider_process"])
        self.assertEqual(
            process["process_paragraphs"],
            [
                "Apply through Woofer to let Northwest Rescue know you're interested.",
                "The rescue reviews fit and reaches out directly if they want to move forward.",
                "Woofer keeps the handoff in your application history so it is easy to pick back up.",
            ],
        )
