from django.test import SimpleTestCase

from adoption.models import Pet
from adoption.services.listing_quality_service import ListingQualityService


class ListingQualityServiceTests(SimpleTestCase):
    def test_complete_listing_is_published(self):
        decision = ListingQualityService.evaluate_canonical_pet(
            {
                "status": "ACTIVE",
                "name": "Mabel",
                "raw_description": (
                    "Friendly adult dog who loves car rides, has done well in foster, "
                    "and enjoys gentle walks with people."
                ),
                "photos": ["https://example.com/mabel.jpg"],
                "age_group": "ADULT",
                "size": "M",
                "sex": "FEMALE",
                "breed_primary": "Terrier",
            }
        )

        self.assertEqual(decision.listing_kind, Pet.ListingKind.ADOPTABLE_PET)
        self.assertEqual(decision.publish_state, Pet.PublishState.PUBLISHED)
        self.assertNotIn("NO_PHOTOS", decision.quality_flags)

    def test_foster_appeal_routes_to_alt_usage(self):
        decision = ListingQualityService.evaluate_canonical_pet(
            {
                "status": "ACTIVE",
                "name": "Marlee (Forever Foster)",
                "raw_description": "This sweet dog is a forever foster and we are looking for a foster home.",
                "photos": ["https://example.com/marlee.jpg"],
                "age_group": "ADULT",
                "size": "M",
                "sex": "FEMALE",
            }
        )

        self.assertEqual(decision.listing_kind, Pet.ListingKind.FOSTER_APPEAL)
        self.assertEqual(decision.publish_state, Pet.PublishState.ALT_USAGE)
        self.assertIn("FOSTER_APPEAL", decision.quality_flags)

    def test_org_promo_routes_to_alt_usage(self):
        decision = ListingQualityService.evaluate_canonical_pet(
            {
                "status": "ACTIVE",
                "name": "Support Our Rescue",
                "raw_description": (
                    "Donate through PayPal or Venmo to support our rescue fundraiser and volunteer effort."
                ),
                "photos": ["https://example.com/org.jpg"],
                "age_group": "ADULT",
                "size": "L",
                "sex": "MALE",
            }
        )

        self.assertEqual(decision.listing_kind, Pet.ListingKind.ORG_PROMO)
        self.assertEqual(decision.publish_state, Pet.PublishState.ALT_USAGE)
        self.assertIn("ORG_PROMO", decision.quality_flags)

    def test_missing_photos_and_description_is_held(self):
        decision = ListingQualityService.evaluate_canonical_pet(
            {
                "status": "ACTIVE",
                "name": "F",
                "raw_description": "",
                "photos": [],
                "age_group": None,
                "size": None,
                "sex": None,
            }
        )

        self.assertEqual(decision.listing_kind, Pet.ListingKind.INCOMPLETE)
        self.assertEqual(decision.publish_state, Pet.PublishState.HELD)
        self.assertIn("NO_PHOTOS", decision.quality_flags)
        self.assertIn("EMPTY_DESCRIPTION", decision.quality_flags)

    def test_inactive_provider_listing_stays_out_of_public_feed(self):
        decision = ListingQualityService.evaluate_canonical_pet(
            {
                "status": "INACTIVE",
                "name": "Already Adopted",
                "raw_description": "A nice dog.",
                "photos": ["https://example.com/adopted.jpg"],
                "age_group": "ADULT",
                "size": "M",
                "sex": "FEMALE",
            }
        )

        self.assertEqual(decision.publish_state, Pet.PublishState.INACTIVE)
        self.assertIn("PROVIDER_INACTIVE", decision.quality_flags)
