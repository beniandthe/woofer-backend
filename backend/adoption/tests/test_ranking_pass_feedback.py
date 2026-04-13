from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from adoption.models import AdopterProfile, Organization, Pet, PetSeen
from adoption.services.pet_feed_service import PetFeedService
from adoption.services.ranking_service import RankingService

User = get_user_model()


class RankingPassFeedbackTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="fit-user", password="pass1234")
        self.profile = AdopterProfile.objects.create(
            user=self.user,
            home_type=AdopterProfile.HomeType.HOUSE,
            activity_level=AdopterProfile.ActivityLevel.HIGH,
            experience_level=AdopterProfile.ExperienceLevel.SOME,
            home_postal_code="98101",
            preferences={},
        )
        self.org = Organization.objects.create(
            source="TEST",
            source_org_id="org-routing",
            name="Routing Org",
            location="Seattle, WA",
            is_active=True,
        )
        self.routed_pet = Pet.objects.create(
            source="TEST",
            external_id="routed",
            organization=self.org,
            name="Routed Pet",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now(),
            photos=[],
            ai_description="Bright, active, and ready for adventure.",
            temperament_tags=[],
            size="L",
        )
        self.normal_pet = Pet.objects.create(
            source="TEST",
            external_id="normal",
            organization=self.org,
            name="Normal Pet",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=self.routed_pet.listed_at,
            photos=[],
            ai_description="Steady and calm.",
            temperament_tags=[],
            size="L",
        )

    def test_pass_feedback_reasons_reward_better_match_profiles(self):
        setattr(
            self.routed_pet,
            "_woofer_pass_feedback",
            {
                "TOO_FAR": 2,
                "NOT_RIGHT_NOW": 1,
                "TOO_BIG": 2,
                "TOO_HIGH_ENERGY": 2,
            },
        )

        score, reasons = RankingService.score_pet(self.routed_pet, profile=self.profile)

        self.assertIn("PASS_FEEDBACK_VISIBILITY_BOOST", reasons)
        self.assertIn("PASS_FEEDBACK_DISTANCE_MATCH", reasons)
        self.assertIn("PASS_FEEDBACK_HOME_MATCH", reasons)
        self.assertIn("PASS_FEEDBACK_ACTIVITY_MATCH", reasons)
        self.assertGreater(score, RankingService._recency_score(self.routed_pet.listed_at))

    def test_feed_uses_pass_feedback_to_reroute_pet(self):
        for index, reason_code in enumerate(["TOO_FAR", "TOO_FAR", "NOT_RIGHT_NOW", "TOO_BIG", "TOO_HIGH_ENERGY"]):
            other_user = User.objects.create_user(username=f"other-{index}", password="pass1234")
            PetSeen.objects.create(user=other_user, pet=self.routed_pet, reason_code=reason_code)

        pets, _ = PetFeedService.get_feed(self.user, cursor=None, limit=10)

        self.assertGreaterEqual(len(pets), 2)
        self.assertEqual(str(pets[0].pet_id), str(self.routed_pet.pet_id))
