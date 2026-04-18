from django.test import TestCase

from adoption.services.media_hygiene_service import MediaHygieneService


class MediaHygieneServiceTests(TestCase):
    def test_clean_photo_urls_dedupes_same_asset_with_width_variants(self):
        urls = [
            "https://images.example.org/pets/maple.jpg?width=100#thumb",
            "https://images.example.org/pets/maple.jpg?width=800",
            "https://images.example.org/pets/juniper.jpg?width=600",
        ]

        cleaned = MediaHygieneService.clean_photo_urls(urls)

        self.assertEqual(
            cleaned,
            [
                "https://images.example.org/pets/maple.jpg?width=100",
                "https://images.example.org/pets/juniper.jpg?width=600",
            ],
        )

    def test_clean_photo_urls_normalizes_case_and_query_order(self):
        urls = [
            "HTTPS://Images.Example.org/pets/maple.jpg?b=2&a=1",
            "https://images.example.org/pets/maple.jpg?a=1&b=2",
        ]

        cleaned = MediaHygieneService.clean_photo_urls(urls)

        self.assertEqual(cleaned, ["https://images.example.org/pets/maple.jpg?a=1&b=2"])

    def test_shortlist_candidate_photo_urls_limits_cleaned_results(self):
        urls = [
            "https://images.example.org/pets/maple.jpg?width=100#thumb",
            "https://images.example.org/pets/maple.jpg?width=800",
            "https://images.example.org/pets/juniper.jpg?width=600",
            "https://images.example.org/pets/oakley.jpg?width=700",
        ]

        shortlist = MediaHygieneService.shortlist_candidate_photo_urls(urls, limit=2)

        self.assertEqual(
            shortlist,
            [
                "https://images.example.org/pets/maple.jpg?width=100",
                "https://images.example.org/pets/juniper.jpg?width=600",
            ],
        )
