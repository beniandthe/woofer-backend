from django.test import SimpleTestCase
from unittest.mock import patch

from adoption.services.pet_detail_presentation_service import PetDetailPresentationService


class _PetStub:
    def __init__(self, **kwargs):
        self.ai_description = kwargs.get("ai_description", "")
        self.raw_description = kwargs.get("raw_description", "")
        self.species = kwargs.get("species", "DOG")
        self.age_group = kwargs.get("age_group", "ADULT")
        self.size = kwargs.get("size", "M")
        self.sex = kwargs.get("sex", "F")
        self.breed_primary = kwargs.get("breed_primary", "Mixed Breed")
        self.breed_secondary = kwargs.get("breed_secondary", "")
        self.is_mixed = kwargs.get("is_mixed", True)
        self._woofer_rank_reasons = kwargs.get("rank_reasons")


class PetDetailPresentationServiceTests(SimpleTestCase):
    def test_build_for_pet_blends_reason_inference_into_summary(self):
        pet = _PetStub(
            ai_description="Calm and affectionate.",
            raw_description="",
            rank_reasons=("PROFILE_HOME_MATCH",),
        )

        display = PetDetailPresentationService.build_for_pet(pet)

        self.assertEqual(
            display["summary"],
            "Could fit comfortably into a smaller-home routine. Calm and affectionate.",
        )

    def test_build_for_pet_keeps_abbreviated_name_together(self):
        pet = _PetStub(
            ai_description="A pup with their own vibe. Ready to meet a new sidekick.",
            raw_description="Mr. Magoo is a gentle, sweet soul who enjoys life's simple pleasures. He loves a quiet routine.",
            rank_reasons=("LONG_STAY_BOOST",),
        )

        display = PetDetailPresentationService.build_for_pet(pet)

        self.assertEqual(
            display["summary"],
            "Still waiting for the right home. Mr. Magoo is a gentle, sweet soul who enjoys life's simple pleasures.",
        )

    @patch(
        "adoption.services.pet_detail_presentation_service.PetAIEnrichmentPublicService.approved_detail_story_for_pet",
        return_value="Hi, I'm Riley and I'm learning to feel safe again.\n\nI light up around other dogs and would love a playful companion.",
    )
    @patch(
        "adoption.services.pet_detail_presentation_service.PetAIEnrichmentPublicService.approved_summary_for_pet",
        return_value="Hi, I'm Riley and I'm learning to feel safe again.",
    )
    def test_build_for_pet_prefers_approved_ai_detail_story(self, _summary_mock, _detail_mock):
        pet = _PetStub(
            ai_description="A pup with their own vibe. Ready to meet a new sidekick.",
            raw_description="Riley is a shy dog who likes other dogs.",
            rank_reasons=(),
        )

        display = PetDetailPresentationService.build_for_pet(pet)

        self.assertEqual(display["summary"], "Hi, I'm Riley and I'm learning to feel safe again.")
        self.assertEqual(
            display["description_paragraphs"],
            ["I light up around other dogs and would love a playful companion."],
        )
