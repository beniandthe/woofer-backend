from django.test import TestCase

from adoption.models import Pet, ProviderPetListing, ProviderPetListingEvent
from adoption.services.listing_quality_service import ListingQualityDecision
from adoption.services.listing_review_service import PROMOTION_PENDING_FLAG, ListingReviewService


class ListingReviewServiceTests(TestCase):
    def test_incomplete_listing_promotes_immediately_when_quality_recovers(self):
        existing = ProviderPetListing.objects.create(
            source="RESCUEGROUPS",
            external_id="P1",
            listing_kind=Pet.ListingKind.INCOMPLETE,
            publish_state=Pet.PublishState.HELD,
            quality_flags=["NO_PHOTOS", "EMPTY_DESCRIPTION"],
            clean_eval_streak=0,
            needs_review=True,
        )

        resolution = ListingReviewService.resolve_transition(
            existing,
            ListingQualityDecision(
                listing_kind=Pet.ListingKind.ADOPTABLE_PET,
                publish_state=Pet.PublishState.PUBLISHED,
                quality_flags=[],
            ),
        )

        self.assertEqual(resolution.publish_state, Pet.PublishState.PUBLISHED)
        self.assertEqual(resolution.transition_kind, ProviderPetListingEvent.TransitionKind.PROMOTED)
        self.assertFalse(resolution.needs_review)

    def test_alt_usage_listing_requires_second_clean_ingest_before_publish(self):
        existing = ProviderPetListing.objects.create(
            source="RESCUEGROUPS",
            external_id="P2",
            listing_kind=Pet.ListingKind.FOSTER_APPEAL,
            publish_state=Pet.PublishState.ALT_USAGE,
            quality_flags=["FOSTER_APPEAL"],
            clean_eval_streak=0,
            needs_review=True,
        )

        resolution = ListingReviewService.resolve_transition(
            existing,
            ListingQualityDecision(
                listing_kind=Pet.ListingKind.ADOPTABLE_PET,
                publish_state=Pet.PublishState.PUBLISHED,
                quality_flags=[],
            ),
        )

        self.assertEqual(resolution.publish_state, Pet.PublishState.HELD)
        self.assertIn(PROMOTION_PENDING_FLAG, resolution.quality_flags)
        self.assertEqual(resolution.clean_eval_streak, 1)
        self.assertEqual(resolution.transition_kind, ProviderPetListingEvent.TransitionKind.PENDING_PROMOTION)

    def test_pending_promotion_listing_publishes_on_second_clean_ingest(self):
        existing = ProviderPetListing.objects.create(
            source="RESCUEGROUPS",
            external_id="P3",
            listing_kind=Pet.ListingKind.ADOPTABLE_PET,
            publish_state=Pet.PublishState.HELD,
            quality_flags=[PROMOTION_PENDING_FLAG],
            clean_eval_streak=1,
            needs_review=True,
        )

        resolution = ListingReviewService.resolve_transition(
            existing,
            ListingQualityDecision(
                listing_kind=Pet.ListingKind.ADOPTABLE_PET,
                publish_state=Pet.PublishState.PUBLISHED,
                quality_flags=[],
            ),
        )

        self.assertEqual(resolution.publish_state, Pet.PublishState.PUBLISHED)
        self.assertNotIn(PROMOTION_PENDING_FLAG, resolution.quality_flags)
        self.assertEqual(resolution.clean_eval_streak, 2)
        self.assertEqual(resolution.transition_kind, ProviderPetListingEvent.TransitionKind.PROMOTED)

    def test_published_listing_demotes_when_quality_regresses(self):
        existing = ProviderPetListing.objects.create(
            source="RESCUEGROUPS",
            external_id="P4",
            listing_kind=Pet.ListingKind.ADOPTABLE_PET,
            publish_state=Pet.PublishState.PUBLISHED,
            quality_flags=[],
            clean_eval_streak=2,
            needs_review=False,
        )

        resolution = ListingReviewService.resolve_transition(
            existing,
            ListingQualityDecision(
                listing_kind=Pet.ListingKind.INCOMPLETE,
                publish_state=Pet.PublishState.HELD,
                quality_flags=["NO_PHOTOS", "EMPTY_DESCRIPTION"],
            ),
        )

        self.assertEqual(resolution.publish_state, Pet.PublishState.HELD)
        self.assertTrue(resolution.needs_review)
        self.assertEqual(resolution.transition_kind, ProviderPetListingEvent.TransitionKind.DEMOTED)
