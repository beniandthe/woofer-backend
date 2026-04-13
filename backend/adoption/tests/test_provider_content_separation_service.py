from django.test import SimpleTestCase

from adoption.services.provider_content_separation_service import ProviderContentSeparationService


class ProviderContentSeparationServiceTests(SimpleTestCase):
    def test_separates_pet_story_from_application_and_rescue_copy(self):
        raw = (
            "Deitz is affectionate and loves squeaky toys. He rides great in the car. "
            "Applications are found on our website www.onedogatatime.us. "
            "Please watch for a welcome email so we can process your application. "
            "Please help us promote our dog of the day by sharing this post."
        )

        separated = ProviderContentSeparationService.separate_description(raw)

        self.assertEqual(
            separated.pet_paragraphs,
            ["Deitz is affectionate and loves squeaky toys. He rides great in the car."],
        )
        self.assertEqual(
            separated.application_paragraphs,
            [
                "Applications are found on our website www.onedogatatime.us. Please watch for a welcome email so we can process your application."
            ],
        )
        self.assertEqual(
            separated.rescue_paragraphs,
            ["Please help us promote our dog of the day by sharing this post."],
        )

    def test_pet_story_text_excludes_application_sentences(self):
        raw = (
            "Helga loves tug and long walks. "
            "Helga's adoption fee is $300. "
            "A home visit requirement applies."
        )

        text = ProviderContentSeparationService.pet_story_text(raw)

        self.assertEqual(text, "Helga loves tug and long walks.")

    def test_separates_applying_language_that_is_really_process_copy(self):
        raw = (
            "Deitz loves car rides and squeaky toys. "
            "When applying to adopt through ODAAT, please know that we take pride in placing our animals appropriately. "
            "We want the best family for them and the perfect fit for your family."
        )

        separated = ProviderContentSeparationService.separate_description(raw)

        self.assertEqual(separated.pet_paragraphs, ["Deitz loves car rides and squeaky toys."])
        self.assertEqual(
            separated.application_paragraphs,
            [
                "When applying to adopt through ODAAT, please know that we take pride in placing our animals appropriately. We want the best family for them and the perfect fit for your family."
            ],
        )
