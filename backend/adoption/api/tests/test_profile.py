import json
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from django.contrib.auth import get_user_model
from adoption.api.serializers.profile import AdopterProfileSerializer
from adoption.models import AdopterProfile


User = get_user_model()

def parse(resp):
    return json.loads(resp.content.decode("utf-8"))

class ProfileEndpointTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="u", password="pass1234")
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_profile_get_creates_default_profile(self):
        resp = self.client.get("/api/v1/profile")
        self.assertEqual(resp.status_code, 200)

        payload = parse(resp)
        self.assertTrue(payload["ok"])

        data = payload["data"]
        self.assertEqual(data["user_id"], str(self.user.id))

        # Default-based optional fields 
        self.assertEqual(data["home_type"], "OTHER")
        self.assertEqual(data["housing_status"], "OTHER")
        self.assertEqual(data["activity_level"], "MED")
        self.assertEqual(data["experience_level"], "SOME")
        self.assertEqual(data["work_schedule"], "OTHER")

        self.assertFalse(data["has_kids"])
        self.assertFalse(data["has_dogs"])
        self.assertFalse(data["has_cats"])

        self.assertEqual(data["preferences"], {})

    def test_profile_put_partial_update_updates_only_provided_fields(self):
        self.client.get("/api/v1/profile")

        body = {
            "home_type": "APARTMENT",
            "housing_status": "RENT",
            "has_cats": True,
            "work_schedule": "HYBRID",
            "preferences": {"max_distance_miles": 25},
        }
        resp = self.client.put("/api/v1/profile", body, format="json")
        self.assertEqual(resp.status_code, 200)

        payload = parse(resp)
        self.assertTrue(payload["ok"])

        data = payload["data"]
        self.assertEqual(data["home_type"], "APARTMENT")
        self.assertEqual(data["housing_status"], "RENT")
        self.assertTrue(data["has_cats"])
        self.assertEqual(data["work_schedule"], "HYBRID")
        self.assertEqual(data["preferences"]["max_distance_miles"], 25)

        # Unspecified fields should remain defaults
        self.assertEqual(data["activity_level"], "MED")
        self.assertEqual(data["experience_level"], "SOME")
        self.assertFalse(data["has_kids"])
        self.assertFalse(data["has_dogs"])

    def test_profile_put_rejects_invalid_choice_values(self):
        self.client.get("/api/v1/profile")

        resp = self.client.put("/api/v1/profile", {"home_type": "CASTLE"}, format="json")
        self.assertEqual(resp.status_code, 400)

        payload = parse(resp)
        self.assertFalse(payload["ok"])
        self.assertIn("error", payload)

    def test_profile_put_ignores_unknown_fields(self):
        self.client.get("/api/v1/profile")

        resp = self.client.put(
            "/api/v1/profile",
            {"unknown_field": "x", "preferences": {"max_distance_miles": 10}},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)

        payload = parse(resp)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["preferences"]["max_distance_miles"], 10)
        self.assertNotIn("unknown_field", payload["data"])

    def test_profile_put_normalizes_structured_preferences(self):
        self.client.get("/api/v1/profile")

        resp = self.client.put(
            "/api/v1/profile",
            {
                "preferences": {
                    "preferred_species": ["cat", "DOG", "dog"],
                    "preferred_sizes": ["L", "S", "L"],
                    "preferred_age_groups": ["adult", "young"],
                    "max_distance_miles": "35",
                    "open_to_foster": True,
                    "unknown_pref": "ignored",
                },
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 200)

        payload = parse(resp)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["preferences"]["preferred_species"], ["DOG", "CAT"])
        self.assertEqual(payload["data"]["preferences"]["preferred_sizes"], ["S", "L"])
        self.assertEqual(payload["data"]["preferences"]["preferred_age_groups"], ["YOUNG", "ADULT"])
        self.assertEqual(payload["data"]["preferences"]["max_distance_miles"], 35)
        self.assertTrue(payload["data"]["preferences"]["open_to_foster"])
        self.assertNotIn("unknown_pref", payload["data"]["preferences"])

    def test_profile_put_rejects_invalid_preferences(self):
        self.client.get("/api/v1/profile")

        resp = self.client.put(
            "/api/v1/profile",
            {
                "preferences": {
                    "preferred_species": ["RABBIT"],
                    "max_distance_miles": 5001,
                },
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

        payload = parse(resp)
        self.assertFalse(payload["ok"])
        error_details = payload["error"]["details"]
        self.assertIn("preferred_species", error_details["preferences"])
        self.assertIn("max_distance_miles", error_details["preferences"])

    def test_profile_serializer_uses_user_id_without_extra_query(self):
        profile = AdopterProfile.objects.get_or_create(user=self.user)[0]

        with CaptureQueriesContext(connection) as captured:
            data = AdopterProfileSerializer(profile).data

        self.assertEqual(data["user_id"], str(self.user.id))
        self.assertEqual(len(captured), 0)

