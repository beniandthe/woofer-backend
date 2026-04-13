from django.test import SimpleTestCase

from adoption.services.feed_card_presentation_service import FeedCardPresentationService


class _PetStub:
    def __init__(self, **kwargs):
        self.ai_description = kwargs.get("ai_description", "")
        self.raw_description = kwargs.get("raw_description", "")
        self.species = kwargs.get("species", "DOG")
        self.age_group = kwargs.get("age_group", "ADULT")
        self.size = kwargs.get("size", "M")


class FeedCardPresentationServiceTests(SimpleTestCase):
    def test_build_for_pet_prefers_story_sentence_when_ai_copy_is_generic(self):
        pet = _PetStub(
            ai_description="A pup with their own vibe. Ready to meet a new sidekick.",
            raw_description="Maple settles in quickly and loves a steady routine. She relaxes best after a calm walk.",
        )

        display = FeedCardPresentationService.build_for_pet(pet)

        self.assertEqual(display["summary"], "Maple settles in quickly and loves a steady routine.")
        self.assertEqual(display["species_label"], "Dog")
        self.assertEqual(display["age_label"], "Adult")
        self.assertEqual(display["size_label"], "Medium")

    def test_build_for_pet_uses_calm_fallback_when_profile_is_light(self):
        pet = _PetStub(
            ai_description="A pup with their own vibe. Looking for a cozy home base.",
            raw_description="",
        )

        display = FeedCardPresentationService.build_for_pet(pet)

        self.assertEqual(display["summary"], "This rescue has shared a lighter profile so far.")
