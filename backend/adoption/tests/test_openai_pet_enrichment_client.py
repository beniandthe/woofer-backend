from django.test import SimpleTestCase

from adoption.services.openai_pet_enrichment_client import (
    OpenAIPetEnrichmentClient,
    OpenAIPetEnrichmentError,
    OpenAIPetEnrichmentRefusal,
)


class OpenAIPetEnrichmentClientTests(SimpleTestCase):
    def test_extract_output_text_prefers_top_level_output_text(self):
        text = OpenAIPetEnrichmentClient._extract_output_text({"output_text": '{"summary":"Hi","fit_signals":[]}'})
        self.assertEqual(text, '{"summary":"Hi","fit_signals":[]}')

    def test_extract_output_text_reads_nested_content_text(self):
        text = OpenAIPetEnrichmentClient._extract_output_text(
            {
                "output": [
                    {
                        "content": [
                            {
                                "type": "output_text",
                                "text": '{"summary":"Hi","fit_signals":[]}',
                            }
                        ]
                    }
                ]
            }
        )
        self.assertEqual(text, '{"summary":"Hi","fit_signals":[]}')

    def test_extract_output_text_raises_for_refusal(self):
        with self.assertRaises(OpenAIPetEnrichmentRefusal):
            OpenAIPetEnrichmentClient._extract_output_text(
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
        with self.assertRaises(OpenAIPetEnrichmentError):
            OpenAIPetEnrichmentClient._extract_output_text({"output": []})
