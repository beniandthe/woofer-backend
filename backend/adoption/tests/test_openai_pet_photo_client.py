from django.test import SimpleTestCase

from adoption.services.openai_pet_photo_client import (
    OpenAIPetPhotoClient,
    OpenAIPetPhotoError,
    OpenAIPetPhotoRefusal,
)


class OpenAIPetPhotoClientTests(SimpleTestCase):
    def test_extract_output_text_prefers_top_level_output_text(self):
        text = OpenAIPetPhotoClient._extract_output_text(
            {
                "output_text": (
                    '{"recommended_cover_index":0,"photo_reviews":'
                    '[{"index":0,"caption":"Dog on grass","quality_flags":[]}]}'
                )
            }
        )
        self.assertIn('"recommended_cover_index":0', text)

    def test_extract_output_text_reads_nested_content_text(self):
        text = OpenAIPetPhotoClient._extract_output_text(
            {
                "output": [
                    {
                        "content": [
                            {
                                "type": "output_text",
                                "text": (
                                    '{"recommended_cover_index":0,"photo_reviews":'
                                    '[{"index":0,"caption":"Dog on grass","quality_flags":[]}]}'
                                ),
                            }
                        ]
                    }
                ]
            }
        )
        self.assertIn('"caption":"Dog on grass"', text)

    def test_extract_output_text_raises_for_refusal(self):
        with self.assertRaises(OpenAIPetPhotoRefusal):
            OpenAIPetPhotoClient._extract_output_text(
                {
                    "output": [
                        {
                            "content": [
                                {
                                    "type": "refusal",
                                    "refusal": "I can’t help with that.",
                                }
                            ]
                        }
                    ]
                }
            )

    def test_extract_output_text_raises_when_missing(self):
        with self.assertRaises(OpenAIPetPhotoError):
            OpenAIPetPhotoClient._extract_output_text({"output": []})
