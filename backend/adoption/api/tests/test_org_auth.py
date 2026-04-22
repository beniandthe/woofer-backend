import json

from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from adoption.models import Organization, OrganizationMembership, Pet


class OrgAuthViewTests(TestCase):
    def test_org_signup_creates_workspace_and_session(self):
        client = APIClient()

        response = client.post(
            "/api/v1/org-auth/signup",
            {
                "first_name": "Mina",
                "last_name": "Lopez",
                "email": "mina@rescue.org",
                "password": "secretpass123",
                "organization_name": "Sunset Rescue",
                "website_url": "https://sunsetrescue.org",
                "location": "Los Angeles, CA",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        payload = json.loads(response.content.decode("utf-8"))
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["user"]["email"], "mina@rescue.org")
        self.assertEqual(payload["data"]["organization"]["name"], "Sunset Rescue")
        self.assertEqual(payload["data"]["membership"]["status"], OrganizationMembership.Status.PENDING)
        self.assertEqual(payload["data"]["workspace_redirect"], "/org/app/")

        membership = OrganizationMembership.objects.select_related("organization", "user").get(
            user__email="mina@rescue.org"
        )
        self.assertEqual(membership.organization.source, "WOOFER_ORG")

        dashboard = client.get("/api/v1/org/dashboard")
        self.assertEqual(dashboard.status_code, 200)
        dashboard_payload = json.loads(dashboard.content.decode("utf-8"))
        self.assertEqual(
            dashboard_payload["data"]["organization"]["name"],
            "Sunset Rescue",
        )

    def test_org_signup_matches_existing_org_by_contact_email_and_auto_activates(self):
        organization = Organization.objects.create(
            source="RESCUEGROUPS",
            source_org_id="rg-1",
            name="Best Friends Animal Society",
            contact_email="team@bestfriends.example",
            location="Los Angeles, CA",
        )
        Pet.objects.create(
            source="RESCUEGROUPS",
            external_id="pet-1",
            organization=organization,
            name="Riley",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            publish_state=Pet.PublishState.PUBLISHED,
        )
        client = APIClient()

        response = client.post(
            "/api/v1/org-auth/signup",
            {
                "first_name": "Nina",
                "last_name": "West",
                "email": "team@bestfriends.example",
                "password": "secretpass123",
                "organization_name": "Best Friends Animal Society",
                "website_url": "https://bestfriends.example",
                "location": "Los Angeles, CA",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        payload = json.loads(response.content.decode("utf-8"))
        self.assertEqual(payload["data"]["membership"]["status"], OrganizationMembership.Status.ACTIVE)
        self.assertEqual(payload["data"]["organization"]["organization_id"], str(organization.organization_id))

    def test_org_login_rejects_user_without_org_membership(self):
        User.objects.create_user(
            username="amy@example.com",
            email="amy@example.com",
            password="secretpass123",
            first_name="Amy",
            last_name="Rivera",
        )
        client = APIClient()

        response = client.post(
            "/api/v1/org-auth/login",
            {
                "email": "amy@example.com",
                "password": "secretpass123",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        payload = json.loads(response.content.decode("utf-8"))
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["code"], "BAD_REQUEST")

    def test_org_login_returns_workspace_for_existing_member(self):
        user = User.objects.create_user(
            username="ops@rescue.org",
            email="ops@rescue.org",
            password="secretpass123",
            first_name="Ops",
            last_name="Lead",
        )
        organization = Organization.objects.create(
            source="WOOFER_ORG",
            source_org_id="woofer-org-1",
            name="Harbor Rescue",
            contact_email="ops@rescue.org",
            location="Long Beach, CA",
        )
        OrganizationMembership.objects.create(
            organization=organization,
            user=user,
            role=OrganizationMembership.Role.OWNER,
            status=OrganizationMembership.Status.ACTIVE,
        )
        client = APIClient()

        response = client.post(
            "/api/v1/org-auth/login",
            {
                "email": "ops@rescue.org",
                "password": "secretpass123",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        payload = json.loads(response.content.decode("utf-8"))
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["organization"]["name"], "Harbor Rescue")

        dashboard = client.get("/api/v1/org/dashboard")
        self.assertEqual(dashboard.status_code, 200)
