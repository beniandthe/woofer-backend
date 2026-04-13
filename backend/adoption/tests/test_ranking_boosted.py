from django.test import SimpleTestCase

from adoption.services.ranking_service import RankingService


class RankingBoostedTests(SimpleTestCase):
    def test_is_boosted_true_when_reasons_present(self):
        self.assertTrue(RankingService.is_boosted(["LONG_STAY_BOOST"]))

    def test_is_boosted_false_when_reasons_empty(self):
        self.assertFalse(RankingService.is_boosted([]))

    def test_is_boosted_false_for_profile_fit_reasons(self):
        self.assertFalse(RankingService.is_boosted(["PROFILE_HOME_MATCH"]))

    def test_is_boosted_false_for_routing_reasons(self):
        self.assertFalse(RankingService.is_boosted(["PASS_FEEDBACK_DISTANCE_MATCH"]))

    def test_is_boosted_true_for_visibility_rerouting_reason(self):
        self.assertTrue(RankingService.is_boosted(["PASS_FEEDBACK_VISIBILITY_BOOST"]))
