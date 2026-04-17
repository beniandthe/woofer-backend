import json

from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User


class AuthViewTests(TestCase):
    def test_signup_creates_user_and_session(self):
        client = APIClient()

        response = client.post(
            "/api/v1/auth/signup",
            {
                "first_name": "Amy",
                "last_name": "Rivera",
                "email": "amy@example.com",
                "password": "secretpass123",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        payload = json.loads(response.content.decode("utf-8"))
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["user"]["email"], "amy@example.com")
        self.assertEqual(payload["data"]["user"]["first_name"], "Amy")
        self.assertEqual(payload["data"]["user"]["last_name"], "Rivera")
        self.assertTrue(User.objects.filter(email="amy@example.com").exists())

        me_response = client.get("/api/v1/me")
        self.assertEqual(me_response.status_code, 200)
        me_payload = json.loads(me_response.content.decode("utf-8"))
        self.assertEqual(me_payload["data"]["first_name"], "Amy")
        self.assertEqual(me_payload["data"]["last_name"], "Rivera")

    def test_signup_requires_last_name(self):
        client = APIClient()

        response = client.post(
            "/api/v1/auth/signup",
            {
                "first_name": "Amy",
                "email": "amy@example.com",
                "password": "secretpass123",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        payload = json.loads(response.content.decode("utf-8"))
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["code"], "BAD_REQUEST")

    def test_login_authenticates_existing_user(self):
        User.objects.create_user(
            username="alex@example.com",
            email="alex@example.com",
            password="secretpass123",
            first_name="Alex",
            last_name="Morgan",
        )
        client = APIClient()

        response = client.post(
            "/api/v1/auth/login",
            {
                "email": "alex@example.com",
                "password": "secretpass123",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        payload = json.loads(response.content.decode("utf-8"))
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["user"]["email"], "alex@example.com")
        self.assertEqual(payload["data"]["user"]["last_name"], "Morgan")

        me_response = client.get("/api/v1/me")
        self.assertEqual(me_response.status_code, 200)

    def test_me_put_updates_account_details_and_email_login(self):
        user = User.objects.create_user(
            username="alex@example.com",
            email="alex@example.com",
            password="secretpass123",
            first_name="Alex",
            last_name="Morgan",
        )
        client = APIClient()
        client.force_authenticate(user=user)

        response = client.put(
            "/api/v1/me",
            {
                "first_name": "Avery",
                "last_name": "Morgan",
                "email": "avery@example.com",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        payload = json.loads(response.content.decode("utf-8"))
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["first_name"], "Avery")
        self.assertEqual(payload["data"]["email"], "avery@example.com")

        user.refresh_from_db()
        self.assertEqual(user.username, "avery@example.com")
        self.assertEqual(user.email, "avery@example.com")

    def test_logout_clears_authenticated_session(self):
        User.objects.create_user(
            username="jordan@example.com",
            email="jordan@example.com",
            password="secretpass123",
        )
        client = APIClient()
        client.post(
            "/api/v1/auth/login",
            {
                "email": "jordan@example.com",
                "password": "secretpass123",
            },
            format="json",
        )

        response = client.post("/api/v1/auth/logout", {}, format="json")

        self.assertEqual(response.status_code, 200)
        payload = json.loads(response.content.decode("utf-8"))
        self.assertTrue(payload["ok"])
        self.assertTrue(payload["data"]["logged_out"])

        me_response = client.get("/api/v1/me")
        self.assertEqual(me_response.status_code, 403)

    def test_login_rejects_bad_credentials(self):
        User.objects.create_user(
            username="taylor@example.com",
            email="taylor@example.com",
            password="secretpass123",
        )
        client = APIClient()

        response = client.post(
            "/api/v1/auth/login",
            {
                "email": "taylor@example.com",
                "password": "wrongpass123",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        payload = json.loads(response.content.decode("utf-8"))
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["code"], "BAD_REQUEST")
