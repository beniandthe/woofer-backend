import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from adoption.models import Pet, ProviderPetListing, ProviderPetListingEvent


User = get_user_model()


class ListingReviewApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="listing-review", password="pass1234")
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.held_listing = ProviderPetListing.objects.create(
            source="RESCUEGROUPS",
            external_id="held-1",
            listing_kind=Pet.ListingKind.INCOMPLETE,
            publish_state=Pet.PublishState.HELD,
            quality_flags=["EMPTY_DESCRIPTION"],
            needs_review=True,
        )
        ProviderPetListingEvent.objects.create(
            listing=self.held_listing,
            decision_source=ProviderPetListingEvent.DecisionSource.INGEST,
            transition_kind=ProviderPetListingEvent.TransitionKind.INITIAL_CLASSIFICATION,
            to_publish_state=Pet.PublishState.HELD,
            to_listing_kind=Pet.ListingKind.INCOMPLETE,
            quality_flags=["EMPTY_DESCRIPTION"],
            note="Initial ingest held this listing.",
        )

        self.alt_listing = ProviderPetListing.objects.create(
            source="RESCUEGROUPS",
            external_id="alt-1",
            listing_kind=Pet.ListingKind.FOSTER_APPEAL,
            publish_state=Pet.PublishState.ALT_USAGE,
            quality_flags=["FOSTER_APPEAL"],
            needs_review=True,
        )
        ProviderPetListingEvent.objects.create(
            listing=self.alt_listing,
            decision_source=ProviderPetListingEvent.DecisionSource.INGEST,
            transition_kind=ProviderPetListingEvent.TransitionKind.RECLASSIFIED,
            to_publish_state=Pet.PublishState.ALT_USAGE,
            to_listing_kind=Pet.ListingKind.FOSTER_APPEAL,
            quality_flags=["FOSTER_APPEAL"],
            note="Stored for alternate usage.",
        )

    def test_listing_review_dashboard_returns_summary_items_and_recent_events(self):
        resp = self.client.get("/api/v1/dashboard/listing-review")
        self.assertEqual(resp.status_code, 200)

        payload = json.loads(resp.content.decode("utf-8"))
        self.assertTrue(payload["ok"])
        data = payload["data"]
        self.assertEqual(data["summary"]["total_count"], 2)
        self.assertEqual(data["summary"]["by_state"]["HELD"], 1)
        self.assertEqual(data["summary"]["by_state"]["ALT_USAGE"], 1)
        self.assertEqual(len(data["items"]), 2)
        self.assertGreaterEqual(len(data["recent_events"]), 2)

    def test_listing_review_dashboard_filters_by_publish_state(self):
        resp = self.client.get("/api/v1/dashboard/listing-review?publish_state=HELD")
        self.assertEqual(resp.status_code, 200)

        payload = json.loads(resp.content.decode("utf-8"))
        items = payload["data"]["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["publish_state"], "HELD")
