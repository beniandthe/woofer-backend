from unittest.mock import ANY, call, patch
import uuid

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from app.api_client import WooferAPIError


def _build_profile(*, zip_code="98101", open_to_foster=False):
    return {
        "ok": True,
        "data": {
            "home_type": "HOUSE",
            "housing_status": "OWN",
            "has_kids": False,
            "has_dogs": True,
            "has_cats": False,
            "display_name": "",
            "profile_headline": "",
            "bio": "",
            "hometown_label": "",
            "has_fenced_yard": False,
            "past_pets_summary": "",
            "primary_caregiver_name": "",
            "secondary_caregiver_name": "",
            "phone_number": "",
            "address_line_1": "",
            "address_line_2": "",
            "city": "",
            "state_region": "",
            "activity_level": "MED",
            "experience_level": "SOME",
            "work_schedule": "REMOTE",
            "notify_new_matches": True,
            "notify_application_updates": True,
            "notify_liked_pet_updates": True,
            "notify_woofer_tips": False,
            "default_feed_mode": "best_match",
            "play_landing_intro": True,
            "reduced_motion": False,
            "id_verification_status": "NOT_STARTED",
            "id_verification_provider": "",
            "id_verification_verified_at": None,
            "id_verification_last_checked_at": None,
            "id_verification_last_error": "",
            "housing_verification_status": "NOT_STARTED",
            "verification_access_status": "NOT_REQUESTED",
            "verification_payment_status": "NONE",
            "verification_payment_paid_at": None,
            "verification_beta_requested_at": None,
            "verification_assets": {
                "id_document": None,
                "residence_proof": None,
                "home_photos": [],
                "counts": {
                    "id_document": 0,
                    "residence_proof": 0,
                    "home_photos": 0,
                },
            },
            "application_ready": False,
            "application_quota": {
                "tier_code": "application_ready",
                "tier_label": "Application-ready",
                "limit": 3,
                "used": 0,
                "remaining": 3,
                "window_days": 30,
                "is_verified_tier": False,
                "next_reset_at": None,
            },
            "can_apply": False,
            "home_postal_code": zip_code,
            "preferences": {
                "preferred_species": ["DOG"],
                "preferred_sizes": ["M"],
                "preferred_age_groups": ["ADULT"],
                "max_distance_miles": 25,
                "open_to_foster": open_to_foster,
            },
        },
    }


def _build_home_dashboard(*, new_match_count=0, shortlist_count=0, alerts=None, new_matches=None):
    return {
        "ok": True,
        "data": {
            "previous_visit_at": "2026-04-10T09:00:00Z" if new_match_count else None,
            "current_visit_at": "2026-04-11T09:00:00Z",
            "new_match_count": new_match_count,
            "new_matches": new_matches or [],
            "shortlist_count": shortlist_count,
            "shortlist_preview": [],
            "application_summary": {
                "total": 1 if alerts else 0,
                "action_required_count": 1 if alerts else 0,
                "waiting_count": 0,
                "follow_up_count": 0,
            },
            "alerts": alerts or [],
        },
    }


def _build_payment_catalog():
    return {
        "ok": True,
        "data": {
            "stripe_enabled": True,
            "full_verification": {
                "code": "full_verification",
                "name": "Woofer Verified",
                "description": "Unlock Stripe Identity, raise your Woofer application limit, add a Woofer Verified badge, and send stronger trust signals to rescues. This is not a background check.",
                "amount_cents": 1200,
                "currency": "usd",
                "stripe_price_id": "price_woofer_verification",
                "price_display": "USD $12.00",
                "enabled": True,
            },
            "donations": [
                {
                    "code": "donation_500",
                    "name": "Support Woofer",
                    "description": "Help cover the trust, review, and rescue handoff work behind the app.",
                    "amount_cents": 500,
                    "currency": "usd",
                    "stripe_price_id": "price_support_500",
                    "payment_link_url": "https://buy.stripe.com/test_support_500",
                    "price_display": "USD $5.00",
                    "enabled": True,
                }
            ],
        },
    }


class LandingAndAuthViewTests(TestCase):
    def test_public_health_endpoint_returns_ok(self):
        response = self.client.get("/health/")

        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(
            response.content,
            {
                "ok": True,
                "data": {
                    "status": "ok",
                    "surface": "web",
                },
            },
        )

    def test_landing_renders_public_entry(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Sign in to Woofer")
        self.assertContains(response, "Adopter app")
        self.assertContains(response, "Create adopter account")
        self.assertContains(response, "Sign in")
        self.assertContains(response, 'href="/org/"')
        self.assertContains(response, "Organization access")
        self.assertContains(response, "landing-intro")
        self.assertContains(response, "landing_intro.js")
        self.assertContains(response, "landing-shell")
        self.assertContains(response, 'href="/support/"')
        self.assertContains(response, 'href="/privacy/"')
        self.assertContains(response, 'href="/terms/"')
        self.assertNotContains(response, "Open local app")
        self.assertNotContains(response, "Sign in to keep your Woofer progress close.")
        self.assertNotContains(response, 'aria-label="Primary"')
        self.assertNotContains(response, "Applications")

    def test_org_access_page_reserves_separate_org_entry_lane(self):
        response = self.client.get("/org/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Organization app")
        self.assertContains(response, "Woofer for rescues and shelters")
        self.assertContains(response, "Create organization account")
        self.assertContains(response, "Organization sign in")
        self.assertContains(response, "hello@woofer.app")
        self.assertContains(response, 'href="/"')

    def test_org_login_page_renders_org_workspace_entry(self):
        response = self.client.get("/org/login/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Sign in to Woofer for organizations")
        self.assertContains(response, "Work email")
        self.assertContains(response, "Organization sign in")
        self.assertContains(response, 'href="/login/"')

    def test_org_signup_page_renders_org_workspace_setup(self):
        response = self.client.get("/org/signup/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Create your organization account")
        self.assertContains(response, "Organization name")
        self.assertContains(response, "Website")
        self.assertContains(response, "Create organization account")

    def test_landing_redirects_authenticated_org_session_to_org_app(self):
        session = self.client.session
        session["woofer_backend_sessionid"] = "session-123"
        session["woofer_backend_account"] = {"email": "ops@rescue.org", "first_name": "Ops"}
        session["woofer_backend_surface"] = "org"
        session.save()

        response = self.client.get("/")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/org/app/")

    def test_privacy_page_renders(self):
        response = self.client.get("/privacy/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "How Woofer handles your information")
        self.assertContains(response, 'href="/support/"')
        self.assertContains(response, 'href="/terms/"')

    def test_terms_page_renders(self):
        response = self.client.get("/terms/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Using Woofer responsibly")
        self.assertContains(response, 'href="/support/"')
        self.assertContains(response, 'href="/privacy/"')

    @patch("app.views.api_get")
    def test_support_page_renders_donation_options(self, mock_api_get):
        mock_api_get.return_value = _build_payment_catalog()

        response = self.client.get("/support/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Support Woofer")
        self.assertContains(response, "USD $5.00")
        self.assertContains(response, 'href="https://buy.stripe.com/test_support_500"')
        self.assertContains(response, 'href="/privacy/"')

    def test_landing_redirects_authenticated_session_to_app(self):
        session = self.client.session
        session["woofer_backend_sessionid"] = "session-123"
        session["woofer_backend_account"] = {"email": "amy@example.com", "first_name": "Amy"}
        session.save()

        response = self.client.get("/")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/app/")

    @patch("app.views.api_login")
    def test_login_posts_and_redirects_to_app(self, mock_api_login):
        response = self.client.post(
            "/login/",
            {
                "email": "amy@example.com",
                "password": "secretpass123",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/app/")
        mock_api_login.assert_called_once()

    @patch("app.views.api_signup")
    def test_signup_posts_and_redirects_to_account_setup(self, mock_api_signup):
        response = self.client.post(
            "/signup/",
            {
                "first_name": "Amy",
                "last_name": "Rivera",
                "email": "amy@example.com",
                "password": "secretpass123",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/account/setup/")
        mock_api_signup.assert_called_once_with(
            ANY,
            first_name="Amy",
            last_name="Rivera",
            email="amy@example.com",
            password="secretpass123",
        )

    @patch("app.views.api_org_login")
    def test_org_login_posts_and_redirects_to_org_app(self, mock_api_org_login):
        response = self.client.post(
            "/org/login/",
            {
                "email": "ops@rescue.org",
                "password": "secretpass123",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/org/app/")
        mock_api_org_login.assert_called_once()

    @patch("app.views.api_org_signup")
    def test_org_signup_posts_and_redirects_to_org_app(self, mock_api_org_signup):
        response = self.client.post(
            "/org/signup/",
            {
                "first_name": "Ops",
                "last_name": "Lead",
                "email": "ops@rescue.org",
                "password": "secretpass123",
                "organization_name": "Harbor Rescue",
                "website_url": "https://harbor.example",
                "location": "Long Beach, CA",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/org/app/")
        mock_api_org_signup.assert_called_once_with(
            ANY,
            first_name="Ops",
            last_name="Lead",
            email="ops@rescue.org",
            password="secretpass123",
            organization_name="Harbor Rescue",
            website_url="https://harbor.example",
            location="Long Beach, CA",
        )

    def test_account_setup_redirects_to_login_without_session(self):
        response = self.client.get("/account/setup/")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/login/?next=%2Faccount%2Fsetup%2F")

    def test_org_dashboard_redirects_to_org_login_without_session(self):
        response = self.client.get("/org/app/")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/org/login/?next=%2Forg%2Fapp%2F")

    @patch("app.views.api_get")
    def test_org_dashboard_renders_workspace_summary(self, mock_api_get):
        session = self.client.session
        session["woofer_backend_sessionid"] = "session-123"
        session["woofer_backend_account"] = {
            "email": "ops@rescue.org",
            "first_name": "Ops",
            "last_name": "Lead",
        }
        session["woofer_backend_surface"] = "org"
        session.save()
        mock_api_get.return_value = {
            "ok": True,
            "data": {
                "organization": {
                    "name": "Harbor Rescue",
                    "contact_email": "ops@rescue.org",
                    "location": "Long Beach, CA",
                    "website_url": "https://harbor.example",
                    "source": "WOOFER_ORG",
                },
                "membership": {
                    "status": "PENDING",
                    "approval_note": "Woofer is reviewing this organization before full org-side access goes live.",
                    "verified_at": None,
                },
                "counts": {
                    "active_pets": 4,
                    "applications": 2,
                    "applicant_messages": 1,
                    "open_payment_requests": 0,
                },
                "payouts": {
                    "status": "NOT_STARTED",
                    "label": "Not started",
                    "summary": "Set up Woofer payouts so adoption payments can stay inside this application thread.",
                    "ready_for_payments": False,
                    "requirements": [],
                },
                "recent_applications": [
                    {
                        "application_id": str(uuid.uuid4()),
                        "pet_name": "Riley",
                        "applicant_name": "Amy Rivera",
                        "review_status": "NEW",
                        "created_at": "2026-04-22T10:00:00Z",
                    }
                ],
            },
        }

        response = self.client.get("/org/app/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Harbor Rescue")
        self.assertContains(response, "Organization workspace")
        self.assertContains(response, "Workspace status")
        self.assertContains(response, "Woofer payouts")
        self.assertContains(response, "Recent applicants")
        mock_api_get.assert_called_once_with("/api/v1/org/dashboard", request=ANY)

    @patch("app.views.api_get")
    def test_account_setup_get_renders_centered_profile_step(self, mock_api_get):
        session = self.client.session
        session["woofer_backend_sessionid"] = "session-123"
        session["woofer_backend_account"] = {
            "email": "amy@example.com",
            "first_name": "Amy",
            "last_name": "Rivera",
        }
        session.save()
        mock_api_get.return_value = {
            "ok": True,
            "data": {
                "home_type": "HOUSE",
                "housing_status": "OWN",
                "has_kids": False,
                "has_dogs": True,
                "has_cats": False,
                "work_schedule": "REMOTE",
                "activity_level": "MED",
                "experience_level": "SOME",
                "home_postal_code": "98101",
                "preferences": {},
            },
        }

        response = self.client.get("/account/setup/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Finish your account")
        self.assertContains(response, "A few details to shape better matches.")
        self.assertContains(response, "Hi Amy.")
        self.assertContains(response, "Children in the home")
        self.assertNotContains(response, 'aria-label="Primary"')
        mock_api_get.assert_called_once_with("/api/v1/profile", request=ANY)


class VerifiedHubGateViewTests(TestCase):
    def test_community_redirects_to_login_without_session(self):
        response = self.client.get("/community/")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response["Location"],
            "/login/?next=%2Fcommunity%2F",
        )

    def test_stories_stays_public_without_session(self):
        response = self.client.get("/stories/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Real journeys from overlooked pets to loved companions.")

    @patch("app.views.api_get")
    def test_community_shows_gate_for_unverified_users(self, mock_api_get):
        session = self.client.session
        session["woofer_backend_sessionid"] = "session-123"
        session["woofer_backend_account"] = {
            "email": "amy@example.com",
            "first_name": "Amy",
            "last_name": "Rivera",
        }
        session.save()
        mock_api_get.return_value = _build_profile()

        response = self.client.get("/community/")

        self.assertEqual(response.status_code, 403)
        self.assertContains(
            response,
            "Community opens with Woofer Verified",
            status_code=403,
        )
        self.assertContains(
            response,
            "Free applications stay separate.",
            status_code=403,
        )
        self.assertContains(
            response,
            'href="/account/verification/"',
            status_code=403,
        )
        self.assertContains(response, 'href="/profile/"', status_code=403)

    @patch("app.views.api_get")
    def test_stories_stays_open_for_unverified_signed_in_users(self, mock_api_get):
        session = self.client.session
        session["woofer_backend_sessionid"] = "session-123"
        session["woofer_backend_account"] = {
            "email": "amy@example.com",
            "first_name": "Amy",
            "last_name": "Rivera",
        }
        session.save()
        mock_api_get.return_value = _build_profile()

        response = self.client.get("/stories/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Real journeys from overlooked pets to loved companions.")

    @patch("app.views.api_get")
    def test_verified_hubs_render_for_verified_users(self, mock_api_get):
        session = self.client.session
        session["woofer_backend_sessionid"] = "session-123"
        session["woofer_backend_account"] = {
            "email": "amy@example.com",
            "first_name": "Amy",
            "last_name": "Rivera",
        }
        session.save()
        verified_profile = _build_profile()
        verified_profile["data"]["id_verification_status"] = "VERIFIED"
        verified_profile["data"]["id_verification_verified_at"] = "2026-04-18T10:00:00Z"
        mock_api_get.return_value = verified_profile

        cases = (
            ("/stories/", "Real journeys from overlooked pets to loved companions."),
            ("/community/", "Curated questions and guidance for adopters, fosters, and rescue supporters."),
        )
        for path, page_copy in cases:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, page_copy)
                self.assertNotContains(response, "opens with Woofer Verified")

    @patch("app.views.api_get")
    def test_account_page_get_renders_sections(self, mock_api_get):
        session = self.client.session
        session["woofer_backend_sessionid"] = "session-123"
        session["woofer_backend_account"] = {
            "email": "amy@example.com",
            "first_name": "Amy",
            "last_name": "Rivera",
        }
        session.save()
        mock_api_get.side_effect = [
            {
                "ok": True,
                "data": {
                    "user_id": "1",
                    "email": "amy@example.com",
                    "first_name": "Amy",
                    "last_name": "Rivera",
                },
            },
            _build_profile(),
        ]

        response = self.client.get("/account/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Your account")
        self.assertContains(response, "Personal details")
        self.assertContains(response, "Address")
        self.assertContains(response, "Notification settings")
        self.assertContains(response, "Verifications")
        self.assertContains(response, "FAQ")
        self.assertContains(response, "Default home feed")
        self.assertContains(response, "account_tabs.js")
        self.assertContains(response, "Open verification setup")
        self.assertContains(response, "Finish your application-ready profile")
        self.assertContains(response, "Application ready")
        self.assertContains(response, "Woofer Verified")
        self.assertNotContains(response, "Home details")
        self.assertNotContains(response, "Play the Woofer intro on public entry")
        mock_api_get.assert_has_calls(
            [
                call("/api/v1/me", request=ANY),
                call("/api/v1/profile", request=ANY),
            ]
        )

    @patch("app.views.api_get")
    def test_account_page_shows_completed_verification_overview(self, mock_api_get):
        session = self.client.session
        session["woofer_backend_sessionid"] = "session-123"
        session["woofer_backend_account"] = {
            "email": "amy@example.com",
            "first_name": "Amy",
            "last_name": "Rivera",
        }
        session.save()
        complete_profile = _build_profile()
        complete_profile["data"].update(
            {
                "application_ready": True,
                "can_apply": True,
                "application_quota": {
                    "tier_code": "woofer_verified",
                    "tier_label": "Woofer Verified",
                    "limit": 10,
                    "used": 2,
                    "remaining": 8,
                    "window_days": 30,
                    "is_verified_tier": True,
                    "next_reset_at": "2026-05-18T11:00:00Z",
                },
                "id_verification_status": "VERIFIED",
                "id_verification_verified_at": "2026-04-18T10:00:00Z",
                "verification_payment_status": "PAID",
                "housing_verification_status": "VERIFIED",
                "verification_assets": {
                    "id_document": None,
                    "residence_proof": {
                        "asset_id": "asset-residence",
                        "original_name": "lease.pdf",
                    },
                    "home_photos": [
                        {
                            "asset_id": "asset-photo",
                            "original_name": "living-room.jpg",
                        }
                    ],
                    "counts": {"id_document": 0, "residence_proof": 1, "home_photos": 1},
                },
                "verification_payment_paid_at": "2026-04-18T11:00:00Z",
            }
        )
        mock_api_get.side_effect = [
            {
                "ok": True,
                "data": {
                    "user_id": "1",
                    "email": "amy@example.com",
                    "first_name": "Amy",
                    "last_name": "Rivera",
                },
            },
            complete_profile,
        ]

        response = self.client.get("/account/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Applications are unlocked and you&#x27;re Woofer Verified")
        self.assertContains(response, "Your free application-ready profile is complete, and Stripe Identity has added Woofer&#x27;s strongest trust badge to your account.")
        self.assertContains(response, "Unlocked")
        self.assertContains(response, "Verified")
        self.assertContains(response, "Verified on Apr 18, 2026")
        self.assertContains(response, "8 of 10 applications left in your current 30-day window.")

    @patch("app.views.api_get")
    def test_account_verification_page_renders_readiness(self, mock_api_get):
        session = self.client.session
        session["woofer_backend_sessionid"] = "session-123"
        session["woofer_backend_account"] = {
            "email": "amy@example.com",
            "first_name": "Amy",
            "last_name": "Rivera",
        }
        session.save()
        ready_profile = _build_profile()
        ready_profile["data"].update(
            {
                "phone_number": "206-555-0102",
                "address_line_1": "123 Main St",
                "city": "Seattle",
                "state_region": "WA",
                "verification_assets": {
                    "id_document": None,
                    "residence_proof": None,
                    "home_photos": [],
                    "counts": {"id_document": 0, "residence_proof": 0, "home_photos": 0},
                },
            }
        )
        mock_api_get.side_effect = [
            {
                "ok": True,
                "data": {
                    "user_id": "1",
                    "email": "amy@example.com",
                    "first_name": "Amy",
                    "last_name": "Rivera",
                },
            },
            ready_profile,
            _build_payment_catalog(),
            ready_profile,
        ]

        response = self.client.get("/account/verification/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Build a trusted application profile")
        self.assertContains(response, "Woofer's mission to ensure that pets find their forever home")
        self.assertContains(response, "Verification setup")
        self.assertContains(response, "Application-ready profile")
        self.assertContains(response, "Free applications unlock once your contact details, proof of residence, and at least one home photo are on file.")
        self.assertContains(response, "Woofer Verified")
        self.assertContains(response, "A one-time upgrade that unlocks Stripe Identity, raises your application limit, adds a verified badge, and gives rescues a stronger trust signal.")
        self.assertContains(response, "Unlock Stripe Identity, raise your Woofer application limit, add a Woofer Verified badge, and send stronger trust signals to rescues.")
        self.assertContains(response, "This is not a background check.")
        self.assertContains(response, "Upload proof of residence")
        self.assertContains(response, "Utility bill in your name")
        self.assertContains(response, "Signed lease")
        self.assertContains(response, "Street address, city, state, and ZIP")
        self.assertContains(response, "Locked")
        self.assertContains(response, "USD $12.00 one time")
        self.assertContains(response, "Unlock Woofer Verified")
        self.assertNotContains(response, "Upload ID")
        self.assertNotContains(response, "This is the minimum step for sending an application.")
        self.assertNotContains(response, "ID verification complete")
        self.assertNotContains(response, "Payment confirmed")

    @patch("app.views.api_get")
    def test_account_verification_page_shows_clear_completed_states(self, mock_api_get):
        session = self.client.session
        session["woofer_backend_sessionid"] = "session-123"
        session["woofer_backend_account"] = {
            "email": "amy@example.com",
            "first_name": "Amy",
            "last_name": "Rivera",
        }
        session.save()
        complete_profile = _build_profile()
        complete_profile["data"].update(
            {
                "application_ready": True,
                "can_apply": True,
                "application_quota": {
                    "tier_code": "woofer_verified",
                    "tier_label": "Woofer Verified",
                    "limit": 10,
                    "used": 2,
                    "remaining": 8,
                    "window_days": 30,
                    "is_verified_tier": True,
                    "next_reset_at": "2026-05-18T11:00:00Z",
                },
                "phone_number": "206-555-0102",
                "address_line_1": "123 Main St",
                "city": "Seattle",
                "state_region": "WA",
                "id_verification_status": "VERIFIED",
                "id_verification_provider": "STRIPE_IDENTITY",
                "id_verification_verified_at": "2026-04-18T10:00:00Z",
                "verification_payment_status": "PAID",
                "verification_payment_paid_at": "2026-04-18T11:00:00Z",
                "housing_verification_status": "IN_REVIEW",
                "verification_assets": {
                    "id_document": None,
                    "residence_proof": {
                        "asset_id": "asset-residence",
                        "original_name": "lease.pdf",
                    },
                    "home_photos": [
                        {
                            "asset_id": "asset-photo",
                            "original_name": "living-room.jpg",
                        }
                    ],
                    "counts": {"id_document": 0, "residence_proof": 1, "home_photos": 1},
                },
            }
        )
        mock_api_get.side_effect = [
            {
                "ok": True,
                "data": {
                    "user_id": "1",
                    "email": "amy@example.com",
                    "first_name": "Amy",
                    "last_name": "Rivera",
                },
            },
            complete_profile,
            _build_payment_catalog(),
            complete_profile,
        ]

        response = self.client.get("/account/verification/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Applications unlocked")
        self.assertContains(response, "Payment confirmed")
        self.assertContains(response, "Woofer Verified is unlocked on this account.")
        self.assertContains(response, "Woofer Verified is active")
        self.assertContains(response, "Unlocked")
        self.assertContains(response, "Verified")
        self.assertContains(response, "Verified on Apr 18, 2026")
        self.assertContains(response, "Paid on Apr 18, 2026")
        self.assertContains(response, "8 of 10 applications left in your current 30-day window.")

    @patch("app.views.api_post")
    @patch("app.views.api_get")
    def test_account_verification_starts_identity_verification(self, mock_api_get, mock_api_post):
        session = self.client.session
        session["woofer_backend_sessionid"] = "session-123"
        session["woofer_backend_account"] = {
            "email": "amy@example.com",
            "first_name": "Amy",
            "last_name": "Rivera",
        }
        session.save()
        ready_profile = _build_profile()
        ready_profile["data"].update(
            {
                "phone_number": "206-555-0102",
                "address_line_1": "123 Main St",
                "city": "Seattle",
                "state_region": "WA",
            }
        )
        mock_api_get.side_effect = [
            {
                "ok": True,
                "data": {
                    "user_id": "1",
                    "email": "amy@example.com",
                    "first_name": "Amy",
                    "last_name": "Rivera",
                },
            },
            ready_profile,
            _build_payment_catalog(),
            ready_profile,
        ]
        mock_api_post.return_value = {
            "ok": True,
            "data": {
                "verification_url": "https://verify.stripe.com/session/test",
            },
        }

        response = self.client.post(
            "/account/verification/",
            {"action": "start_identity_verification"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "https://verify.stripe.com/session/test")
        mock_api_post.assert_called_once_with(
            "/api/v1/profile/verification/id/start",
            {"return_url": "http://testserver/account/verification/?identity=return"},
            request=ANY,
        )

    @patch("app.views.api_post")
    def test_account_verification_identity_return_marks_verified(self, mock_api_post):
        session = self.client.session
        session["woofer_backend_sessionid"] = "session-123"
        session["woofer_backend_account"] = {
            "email": "amy@example.com",
            "first_name": "Amy",
            "last_name": "Rivera",
        }
        session.save()
        mock_api_post.return_value = {
            "ok": True,
            "data": {
                **_build_profile()["data"],
                "id_verification_status": "VERIFIED",
                "id_verification_provider": "STRIPE_IDENTITY",
            },
        }

        response = self.client.get("/account/verification/?identity=return")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/account/verification/?msg=identity_verified")
        mock_api_post.assert_called_once_with(
            "/api/v1/profile/verification/id/confirm",
            {},
            request=ANY,
        )

    @patch("app.views.api_post")
    @patch("app.views.api_get")
    def test_account_verification_starts_full_verification_checkout(self, mock_api_get, mock_api_post):
        session = self.client.session
        session["woofer_backend_sessionid"] = "session-123"
        session["woofer_backend_account"] = {
            "email": "amy@example.com",
            "first_name": "Amy",
            "last_name": "Rivera",
        }
        session.save()
        ready_profile = _build_profile()
        mock_api_get.side_effect = [
            {
                "ok": True,
                "data": {
                    "user_id": "1",
                    "email": "amy@example.com",
                    "first_name": "Amy",
                    "last_name": "Rivera",
                },
            },
            ready_profile,
            _build_payment_catalog(),
        ]
        mock_api_post.return_value = {
            "ok": True,
            "data": {
                "checkout_url": "https://checkout.stripe.com/test-session",
            },
        }

        response = self.client.post(
            "/account/verification/",
            {"action": "start_full_verification_checkout"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "https://checkout.stripe.com/test-session")
        mock_api_post.assert_called_once()

    @patch("app.views.api_post")
    @patch("app.views.api_get")
    def test_support_page_starts_donation_checkout(self, mock_api_get, mock_api_post):
        mock_api_get.return_value = _build_payment_catalog()
        mock_api_post.return_value = {
            "ok": True,
            "data": {
                "checkout_url": "https://checkout.stripe.com/donate-session",
            },
        }

        response = self.client.post(
            "/support/",
            {
                "action": "start_donation_checkout",
                "amount_cents": "500",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "https://checkout.stripe.com/donate-session")

    @patch("app.views.api_put")
    @patch("app.views.api_get")
    def test_account_page_post_saves_account_and_profile(self, mock_api_get, mock_api_put):
        session = self.client.session
        session["woofer_backend_sessionid"] = "session-123"
        session["woofer_backend_account"] = {
            "email": "amy@example.com",
            "first_name": "Amy",
            "last_name": "Rivera",
        }
        session.save()
        mock_api_get.side_effect = [
            {
                "ok": True,
                "data": {
                    "user_id": "1",
                    "email": "amy@example.com",
                    "first_name": "Amy",
                    "last_name": "Rivera",
                },
            },
            _build_profile(),
        ]

        response = self.client.post(
            "/account/",
            {
                "first_name": "Amy",
                "last_name": "Rivera",
                "email": "amy@example.com",
                "phone_number": "206-555-0102",
                "address_line_1": "123 Main St",
                "address_line_2": "Unit 2",
                "city": "Seattle",
                "state_region": "WA",
                "home_postal_code": "98101",
                "home_type": "HOUSE",
                "housing_status": "OWN",
                "work_schedule": "REMOTE",
                "activity_level": "MED",
                "experience_level": "SOME",
                "has_dogs": "on",
                "notify_new_matches": "on",
                "notify_application_updates": "on",
                "notify_liked_pet_updates": "on",
                "default_feed_mode": "nearby",
                "play_landing_intro": "on",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/account/?msg=saved")
        mock_api_put.assert_has_calls(
            [
                call(
                    "/api/v1/me",
                    {
                        "first_name": "Amy",
                        "last_name": "Rivera",
                        "email": "amy@example.com",
                    },
                    request=ANY,
                ),
                call(
                    "/api/v1/profile",
                    {
                        "home_type": "HOUSE",
                        "housing_status": "OWN",
                        "has_kids": False,
                        "has_dogs": True,
                        "has_cats": False,
                        "phone_number": "206-555-0102",
                        "address_line_1": "123 Main St",
                        "address_line_2": "Unit 2",
                        "city": "Seattle",
                        "state_region": "WA",
                        "home_postal_code": "98101",
                        "work_schedule": "REMOTE",
                        "activity_level": "MED",
                        "experience_level": "SOME",
                        "notify_new_matches": True,
                        "notify_application_updates": True,
                        "notify_liked_pet_updates": True,
                        "notify_woofer_tips": False,
                        "default_feed_mode": "nearby",
                        "play_landing_intro": True,
                        "reduced_motion": False,
                        "preferences": {"preferred_species": ["DOG"], "preferred_sizes": ["M"], "preferred_age_groups": ["ADULT"], "max_distance_miles": 25, "open_to_foster": False},
                    },
                    request=ANY,
                ),
            ]
        )

    @patch("app.views.api_put")
    @patch("app.views.api_get")
    def test_account_setup_post_saves_profile_and_redirects_to_app(self, mock_api_get, mock_api_put):
        session = self.client.session
        session["woofer_backend_sessionid"] = "session-123"
        session["woofer_backend_account"] = {
            "email": "amy@example.com",
            "first_name": "Amy",
            "last_name": "Rivera",
        }
        session.save()
        mock_api_get.return_value = {
            "ok": True,
            "data": {
                "home_type": "OTHER",
                "housing_status": "OTHER",
                "has_kids": False,
                "has_dogs": False,
                "has_cats": False,
                "work_schedule": "OTHER",
                "activity_level": "MED",
                "experience_level": "SOME",
                "home_postal_code": "",
                "preferences": {"preferred_species": ["DOG"]},
            },
        }

        response = self.client.post(
            "/account/setup/",
            {
                "home_type": "HOUSE",
                "housing_status": "RENT",
                "has_kids": "on",
                "has_dogs": "on",
                "home_postal_code": "97209",
                "work_schedule": "HYBRID",
                "activity_level": "HIGH",
                "experience_level": "EXPERIENCED",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/app/?msg=account_setup_saved")
        mock_api_put.assert_called_once_with(
            "/api/v1/profile",
            {
                "home_type": "HOUSE",
                "housing_status": "RENT",
                "has_kids": True,
                "has_dogs": True,
                "has_cats": False,
                "display_name": "",
                "profile_headline": "",
                "bio": "",
                "hometown_label": "",
                "has_fenced_yard": False,
                "past_pets_summary": "",
                "primary_caregiver_name": "",
                "secondary_caregiver_name": "",
                "work_schedule": "HYBRID",
                "activity_level": "HIGH",
                "experience_level": "EXPERIENCED",
                "home_postal_code": "97209",
                "preferences": {"preferred_species": ["DOG"]},
            },
            request=ANY,
        )

    @patch("app.views.api_get")
    def test_app_home_redirects_to_login_when_backend_auth_expires(self, mock_api_get):
        mock_api_get.side_effect = WooferAPIError(
            403,
            {
                "ok": False,
                "error": {
                    "code": "FORBIDDEN",
                    "message": "Forbidden.",
                },
            },
        )

        response = self.client.get("/app/")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/login/?next=%2Fapp%2F")


class HomeViewTests(TestCase):
    @patch("app.views.api_get")
    def test_home_renders_personalized_feed_and_match_profile(self, mock_api_get):
        pet_1 = str(uuid.uuid4())
        pet_2 = str(uuid.uuid4())
        mock_api_get.side_effect = [
            _build_home_dashboard(
                new_match_count=1,
                shortlist_count=1,
                alerts=[
                    {
                        "kind": "application",
                        "title": "1 application needs your next step",
                        "body": "Woofer is holding the thread so you can pick back up where rescues need something from you.",
                        "href": "/applications/",
                        "action_label": "Review applications",
                    }
                ],
                new_matches=[
                    {
                        "pet_id": str(uuid.uuid4()),
                        "name": "Otis",
                        "species": "DOG",
                        "age_group": "ADULT",
                        "size": "M",
                        "ai_description": "New and steady.",
                        "display": {
                            "summary": "New and steady.",
                            "species_label": "Dog",
                            "age_label": "Adult",
                            "size_label": "Medium",
                        },
                        "organization": {"name": "Paws Rescue", "location": "Seattle, WA"},
                    }
                ],
            ),
            _build_profile(),
            {
                "ok": True,
                "data": {
                    "items": [
                            {
                                "pet_id": pet_1,
                                "name": "Maple",
                                "species": "DOG",
                                "age_group": "ADULT",
                                "size": "M",
                                "photos": [],
                                "ai_description": "Gentle and ready for a calm home.",
                                "display": {
                                    "summary": "I settle in quickly, love a steady routine, and feel most at home when evenings stay calm and cozy. I open up best with patient people who enjoy quieter nights and gentle companionship.",
                                    "species_label": "Dog",
                                    "age_label": "Adult",
                                    "size_label": "Medium",
                                },
                                "organization": {"name": "Paws Rescue", "location": "Seattle, WA"},
                            "why_shown": ["LONG_STAY_BOOST"],
                        },
                        {
                            "pet_id": pet_2,
                            "name": "Juniper",
                            "species": "CAT",
                            "age_group": "YOUNG",
                            "size": "S",
                            "photos": [],
                            "ai_description": "Playful and curious.",
                            "display": {
                                "summary": "Playful and curious.",
                                "species_label": "Cat",
                                "age_label": "Young",
                                "size_label": "Small",
                            },
                            "organization": {"name": "Paws Rescue", "location": "Seattle, WA"},
                            "why_shown": [],
                        },
                    ],
                    "next_cursor": None,
                },
            },
            {"ok": True, "data": {"items": [{"pet": {"pet_id": pet_1}}]}},
        ]

        response = self.client.get("/app/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Maple")
        self.assertContains(response, "Juniper")
        self.assertContains(response, "Liked")
        self.assertContains(response, "New since your last visit")
        self.assertContains(response, "Otis")
        self.assertContains(response, "Medium")
        self.assertContains(response, "Likes")
        self.assertContains(response, "Current design implementation (beta)")
        self.assertContains(response, "v1.1 next")
        self.assertNotContains(response, "Waiting longer")
        self.assertContains(response, "woofer-logo-exact.png")
        self.assertContains(response, "landing-intro")
        self.assertContains(response, "landing_intro.js")
        self.assertNotContains(response, "woofer-mark-dog.svg")
        self.assertNotContains(response, "woofer-mark-cat.svg")
        self.assertContains(response, "Nunito+Sans")
        self.assertContains(response, "family=Manrope")
        self.assertContains(response, "data-feed-pager")
        self.assertContains(response, 'data-feed-url="/app/feed/page/"')
        self.assertContains(response, 'data-page-size="3"')
        self.assertContains(response, "Show next pets")
        self.assertContains(response, "Showing 1-2")
        self.assertContains(response, "Read more")
        self.assertContains(response, "feed-card__intro")
        self.assertContains(response, "home_feed.js")
        self.assertContains(response, "feed-grid--stable-size")
        self.assertNotContains(response, "Pass for now")
        mock_api_get.assert_has_calls(
            [
                call("/api/v1/dashboard/home", request=ANY),
                call("/api/v1/profile", request=ANY),
                call("/api/v1/pets", request=ANY, params={"limit": 3, "mode": "best_match"}),
                call("/api/v1/interests", request=ANY),
            ]
        )

    @patch("app.views.api_get")
    def test_home_passes_selected_mode_to_api(self, mock_api_get):
        mock_api_get.side_effect = [
            _build_home_dashboard(),
            _build_profile(),
            {"ok": True, "data": {"items": [], "next_cursor": None}},
            {"ok": True, "data": {"items": []}},
        ]

        response = self.client.get("/app/?mode=newest")

        self.assertEqual(response.status_code, 200)
        mock_api_get.assert_has_calls(
            [
                call("/api/v1/dashboard/home", request=ANY),
                call("/api/v1/profile", request=ANY),
                call("/api/v1/pets", request=ANY, params={"limit": 3, "mode": "newest"}),
                call("/api/v1/interests", request=ANY),
            ]
        )

    @patch("app.views.api_get")
    def test_home_uses_profile_default_feed_mode_when_query_is_absent(self, mock_api_get):
        profile = _build_profile()
        profile["data"]["default_feed_mode"] = "nearby"
        mock_api_get.side_effect = [
            _build_home_dashboard(),
            profile,
            {"ok": True, "data": {"items": [], "next_cursor": None}},
            {"ok": True, "data": {"items": []}},
        ]

        response = self.client.get("/app/")

        self.assertEqual(response.status_code, 200)
        mock_api_get.assert_any_call("/api/v1/pets", request=ANY, params={"limit": 3, "mode": "nearby"})

    @patch("app.views.api_get")
    def test_home_nearby_without_zip_falls_back_to_best_match(self, mock_api_get):
        mock_api_get.side_effect = [
            _build_home_dashboard(),
            _build_profile(zip_code=""),
            {"ok": True, "data": {"items": [], "next_cursor": None}},
            {"ok": True, "data": {"items": []}},
        ]

        response = self.client.get("/app/?mode=nearby")

        self.assertEqual(response.status_code, 200)
        mock_api_get.assert_any_call("/api/v1/pets", request=ANY, params={"limit": 3, "mode": "best_match"})
        self.assertNotContains(response, "Add your ZIP code in Match Profile to sort this feed by distance.")

    @patch("app.views.api_get")
    def test_home_feed_page_returns_next_batch_markup(self, mock_api_get):
        pet_1 = str(uuid.uuid4())
        pet_2 = str(uuid.uuid4())
        pet_3 = str(uuid.uuid4())
        mock_api_get.side_effect = [
            {
                "ok": True,
                "data": {
                    "items": [
                        {
                            "pet_id": pet_1,
                            "name": "Mabel",
                            "species": "DOG",
                            "age_group": "ADULT",
                            "size": "M",
                            "photos": [],
                            "ai_description": "Steady and sweet.",
                            "display": {
                                "summary": "Steady and sweet.",
                                "species_label": "Dog",
                                "age_label": "Adult",
                                "size_label": "Medium",
                            },
                            "organization": {"name": "Paws Rescue", "location": "Seattle, WA"},
                            "why_shown": [],
                        },
                        {
                            "pet_id": pet_2,
                            "name": "Juniper",
                            "species": "CAT",
                            "age_group": "YOUNG",
                            "size": "S",
                            "photos": [],
                            "ai_description": "Curious and bright.",
                            "display": {
                                "summary": "Curious and bright.",
                                "species_label": "Cat",
                                "age_label": "Young",
                                "size_label": "Small",
                            },
                            "organization": {"name": "Paws Rescue", "location": "Seattle, WA"},
                            "why_shown": [],
                        },
                        {
                            "pet_id": pet_3,
                            "name": "Otis",
                            "species": "DOG",
                            "age_group": "ADULT",
                            "size": "L",
                            "photos": [],
                            "ai_description": "Calm and grounded.",
                            "display": {
                                "summary": "Calm and grounded.",
                                "species_label": "Dog",
                                "age_label": "Adult",
                                "size_label": "Large",
                            },
                            "organization": {"name": "Paws Rescue", "location": "Seattle, WA"},
                            "why_shown": ["LONG_STAY_BOOST"],
                        },
                    ],
                    "next_cursor": "cursor-next",
                },
            },
            {"ok": True, "data": {"items": [{"pet": {"pet_id": pet_2}}]}},
        ]

        response = self.client.get("/app/feed/page/?mode=newest&cursor=cursor-1")
        payload = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["count"], 3)
        self.assertEqual(payload["next_cursor"], "cursor-next")
        self.assertIn("Mabel", payload["html"])
        self.assertIn("Otis", payload["html"])
        self.assertIn('value="/app/?mode=newest"', payload["html"])
        mock_api_get.assert_has_calls(
            [
                call("/api/v1/pets", request=ANY, params={"limit": 3, "mode": "newest", "cursor": "cursor-1"}),
                call("/api/v1/interests", request=ANY),
            ]
        )

    @patch("app.views.api_get")
    def test_home_api_error_renders_calm_recovery_state(self, mock_api_get):
        mock_api_get.side_effect = WooferAPIError(
            502,
            {
                "ok": False,
                "error": {
                    "code": "BACKEND_UNREACHABLE",
                    "message": "Backend API is unreachable.",
                },
                "request_id": "req_home_123",
            },
        )

        response = self.client.get("/app/")

        self.assertEqual(response.status_code, 502)
        self.assertContains(response, "We hit a temporary snag.", status_code=502)
        self.assertContains(response, "Request ID req_home_123", status_code=502)
        self.assertContains(response, "Open applications", status_code=502)
        self.assertContains(response, "Technical details", status_code=502)


class ProfileViewTests(TestCase):
    @patch("app.views.api_get")
    def test_profile_get_renders_identity_profile_and_match_focus(self, mock_api_get):
        session = self.client.session
        session["woofer_backend_sessionid"] = "session-123"
        session.save()
        mock_api_get.side_effect = [
            {
                "ok": True,
                "data": {
                    "user_id": "1",
                    "email": "amy@example.com",
                    "first_name": "Amy",
                    "last_name": "Rivera",
                    "created_at": "2026-04-01T10:00:00Z",
                },
            },
            {
                "ok": True,
                "data": {
                    "display_name": "Amy + Otis",
                    "profile_headline": "Building a calm, dog-loving home in Los Angeles.",
                    "bio": "I work from home, love senior dogs, and want a profile that feels warm and honest.",
                    "hometown_label": "Los Angeles, CA",
                    "home_type": "APARTMENT",
                    "housing_status": "RENT",
                    "has_kids": True,
                    "has_dogs": False,
                    "has_cats": True,
                    "has_fenced_yard": False,
                    "activity_level": "LOW",
                    "experience_level": "NEW",
                    "work_schedule": "REMOTE",
                    "past_pets_summary": "Grew up with two rescue dogs and helped care for a senior beagle.",
                    "primary_caregiver_name": "Amy",
                    "secondary_caregiver_name": "Jordan",
                    "home_postal_code": "60614",
                    "application_ready": True,
                    "verification_payment_status": "NONE",
                    "id_verification_status": "NOT_STARTED",
                    "preferences": {
                        "preferred_species": ["CAT"],
                        "preferred_sizes": ["S"],
                        "preferred_age_groups": ["ADULT", "SENIOR"],
                        "max_distance_miles": 15,
                        "open_to_foster": True,
                    },
                },
            },
            {"ok": True, "data": {"items": [{}, {}]}},
            {"ok": True, "data": {"items": [{}]}},
        ]

        response = self.client.get("/profile/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Your profile")
        self.assertContains(response, "Amy + Otis")
        self.assertContains(response, "Building a calm, dog-loving home in Los Angeles.")
        self.assertContains(response, "Los Angeles, CA")
        self.assertContains(response, "Active likes")
        self.assertContains(response, "Applications")
        self.assertContains(response, "Grew up with two rescue dogs")
        self.assertContains(response, "Within 15 miles")
        self.assertContains(response, "Open to fostering")
        self.assertContains(response, "Primary caregiver")
        mock_api_get.assert_has_calls(
            [
                call("/api/v1/me", request=ANY),
                call("/api/v1/profile", request=ANY),
                call("/api/v1/interests", request=ANY),
                call("/api/v1/applications", request=ANY),
            ]
        )

    @patch("app.views.api_put")
    @patch("app.views.api_get")
    def test_profile_post_sends_identity_and_match_preferences(self, mock_api_get, mock_api_put):
        session = self.client.session
        session["woofer_backend_sessionid"] = "session-123"
        session.save()
        mock_api_get.side_effect = [
            {
                "ok": True,
                "data": {
                    "user_id": "1",
                    "email": "amy@example.com",
                    "first_name": "Amy",
                    "last_name": "Rivera",
                    "created_at": "2026-04-01T10:00:00Z",
                },
            },
            {
                "ok": True,
                "data": {
                    "display_name": "",
                    "profile_headline": "",
                    "bio": "",
                    "hometown_label": "",
                    "home_type": "OTHER",
                    "housing_status": "OTHER",
                    "has_kids": False,
                    "has_dogs": False,
                    "has_cats": False,
                    "has_fenced_yard": False,
                    "past_pets_summary": "",
                    "primary_caregiver_name": "",
                    "secondary_caregiver_name": "",
                    "activity_level": "MED",
                    "experience_level": "SOME",
                    "work_schedule": "OTHER",
                    "home_postal_code": "",
                    "preferences": {"hard_constraints": ["good with kids"]},
                },
            },
        ]

        response = self.client.post(
            "/profile/",
            {
                "display_name": "Amy + Otis",
                "profile_headline": "A calm home for overlooked pets.",
                "bio": "I work remotely and take adoption seriously.",
                "hometown_label": "Los Angeles, CA",
                "home_type": "HOUSE",
                "housing_status": "OWN",
                "has_kids": "on",
                "has_dogs": "on",
                "has_fenced_yard": "on",
                "primary_caregiver_name": "Amy",
                "secondary_caregiver_name": "Jordan",
                "past_pets_summary": "Raised with rescue dogs.",
                "work_schedule": "REMOTE",
                "activity_level": "HIGH",
                "experience_level": "EXPERIENCED",
                "home_postal_code": "97209",
                "max_distance_miles": "40",
                "preferred_species": ["DOG", "CAT"],
                "preferred_sizes": ["M", "L"],
                "preferred_age_groups": ["YOUNG", "ADULT"],
                "open_to_foster": "on",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/profile/?msg=saved")
        mock_api_put.assert_called_once_with(
            "/api/v1/profile",
            {
                "home_type": "HOUSE",
                "housing_status": "OWN",
                "has_kids": True,
                "has_dogs": True,
                "has_cats": False,
                "display_name": "Amy + Otis",
                "profile_headline": "A calm home for overlooked pets.",
                "bio": "I work remotely and take adoption seriously.",
                "hometown_label": "Los Angeles, CA",
                "has_fenced_yard": True,
                "past_pets_summary": "Raised with rescue dogs.",
                "primary_caregiver_name": "Amy",
                "secondary_caregiver_name": "Jordan",
                "work_schedule": "REMOTE",
                "activity_level": "HIGH",
                "experience_level": "EXPERIENCED",
                "home_postal_code": "97209",
                "preferences": {
                    "hard_constraints": ["good with kids"],
                    "preferred_species": ["DOG", "CAT"],
                    "preferred_sizes": ["M", "L"],
                    "preferred_age_groups": ["YOUNG", "ADULT"],
                    "max_distance_miles": "40",
                    "open_to_foster": True,
                },
            },
            request=ANY,
        )


class ShortlistViewTests(TestCase):
    @patch("app.views.api_get")
    def test_shortlist_renders_items_and_compare_controls(self, mock_api_get):
        pet_id = str(uuid.uuid4())
        mock_api_get.return_value = {
            "ok": True,
            "data": {
                "items": [
                    {
                        "interest_id": str(uuid.uuid4()),
                        "created_at": "2026-04-10T12:00:00Z",
                        "pet": {
                            "pet_id": pet_id,
                            "name": "Daisy",
                            "ai_description": "Sweet and easygoing.",
                            "organization": {"name": "Northwest Rescue", "location": "Portland, OR"},
                        },
                    }
                ]
            },
        }

        response = self.client.get("/likes/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Likes")
        self.assertContains(response, "Daisy")
        self.assertContains(response, "Compare selected")
        self.assertContains(response, 'type="checkbox"', html=False)

    def test_legacy_shortlist_route_redirects_to_likes(self):
        response = self.client.get("/shortlist/")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/likes/")

    def test_legacy_interests_route_redirects_to_shortlist(self):
        response = self.client.get("/interests/")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/likes/")

    @patch("app.views.api_delete")
    def test_unlike_pet_redirects_back_with_message(self, mock_api_delete):
        pet_id = uuid.uuid4()

        response = self.client.post(
            f"/pets/{pet_id}/unlike/",
            {"next": "/likes/?mode=overlooked"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/likes/?mode=overlooked&msg=removed")
        mock_api_delete.assert_called_once_with(f"/api/v1/pets/{pet_id}/interest", request=ANY)


class CompareViewTests(TestCase):
    @patch("app.views.api_get")
    def test_compare_requires_at_least_two_pets(self, mock_api_get):
        response = self.client.get(f"/compare/?pet_id={uuid.uuid4()}")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/likes/?msg=compare_min")
        mock_api_get.assert_not_called()

    @patch("app.views.api_get")
    def test_compare_renders_selected_pets(self, mock_api_get):
        pet_1 = str(uuid.uuid4())
        pet_2 = str(uuid.uuid4())
        mock_api_get.return_value = {
            "ok": True,
            "data": {
                "items": [
                    {
                        "pet_id": pet_1,
                        "name": "Maple",
                        "species": "DOG",
                        "age_group": "ADULT",
                        "size": "M",
                        "sex": "F",
                        "breed_primary": "Mixed Breed",
                        "breed_secondary": "",
                        "is_mixed": True,
                        "photos": [],
                        "ai_description": "Steady and sweet.",
                        "display": {
                            "summary": "Steady and sweet.",
                            "species_label": "Dog",
                            "age_label": "Adult",
                            "size_label": "Medium",
                            "sex_label": "Female",
                            "breed_label": "Mixed Breed mix",
                            "temperament_labels": ["Gentle"],
                            "support_need_labels": [],
                        },
                        "temperament_tags": ["gentle"],
                        "special_needs_flags": [],
                        "why_shown": ["LONG_STAY_BOOST"],
                        "organization": {"name": "Paws Rescue", "location": "Seattle, WA"},
                        "apply_hint": "Expect a foster interview.",
                    },
                    {
                        "pet_id": pet_2,
                        "name": "Juniper",
                        "species": "CAT",
                        "age_group": "YOUNG",
                        "size": "S",
                        "sex": "F",
                        "breed_primary": "Domestic Shorthair",
                        "breed_secondary": "",
                        "is_mixed": False,
                        "photos": [],
                        "ai_description": "Curious and bright.",
                        "display": {
                            "summary": "Curious and bright.",
                            "species_label": "Cat",
                            "age_label": "Young",
                            "size_label": "Small",
                            "sex_label": "Female",
                            "breed_label": "Domestic Shorthair",
                            "temperament_labels": ["Playful"],
                            "support_need_labels": [],
                        },
                        "temperament_tags": ["playful"],
                        "special_needs_flags": [],
                        "why_shown": [],
                        "organization": {"name": "Paws Rescue", "location": "Seattle, WA"},
                        "apply_hint": "",
                    },
                ]
            },
        }

        response = self.client.get(f"/compare/?pet_id={pet_1}&pet_id={pet_2}")

        self.assertEqual(response.status_code, 200)
        mock_api_get.assert_called_once_with(
            "/api/v1/pets/compare",
            request=ANY,
            params=[("pet_id", pet_1), ("pet_id", pet_2)],
        )
        self.assertContains(response, "Compare liked pets")
        self.assertContains(response, "Maple")
        self.assertContains(response, "Juniper")
        self.assertContains(response, "Medium")
        self.assertContains(response, "Female")
        self.assertNotContains(response, "Why Woofer surfaced this pet")

class ApplicationJourneyViewTests(TestCase):
    @patch("app.views.api_get")
    def test_apply_pet_get_renders_message_form_and_process_details(self, mock_api_get):
        pet_id = str(uuid.uuid4())
        profile = _build_profile()
        profile["data"]["can_apply"] = True
        mock_api_get.side_effect = [
            profile,
            {
                "ok": True,
                "data": {
                    "pet_id": pet_id,
                    "name": "Mabel",
                    "apply_hint": "Finish the rescue questionnaire.",
                    "organization": {"name": "Paws Rescue", "location": "Seattle, WA"},
                    "adoption": {
                        "fee": "$225",
                        "requirements": ["Requires a yard", "Good with kids"],
                        "apply_url": "https://example.org/apply",
                        "adoption_url": "https://example.org/adopt",
                        "process_overview": "Complete the rescue questionnaire and schedule a meet-and-greet.",
                        "meet_pets": "Meet pets on weekends by appointment.",
                        "common_application_accepted": True,
                    },
                },
            },
        ]

        response = self.client.get(f"/pets/{pet_id}/apply/")

        self.assertEqual(response.status_code, 200)
        mock_api_get.assert_has_calls(
            [
                call("/api/v1/profile", request=ANY),
                call(f"/api/v1/pets/{pet_id}", request=ANY),
            ]
        )
        self.assertContains(response, "Reach out about Mabel")
        self.assertContains(response, "Add a note for the rescue")
        self.assertContains(response, "Adoption fee:")
        self.assertContains(response, "$225")
        self.assertContains(response, "Requires a yard")
        self.assertContains(response, "common application")

    @patch("app.views.api_get")
    @patch("app.views.api_post")
    def test_apply_pet_renders_journey_and_related_matches(self, mock_api_post, mock_api_get):
        pet_id = uuid.uuid4()
        profile = _build_profile()
        profile["data"]["can_apply"] = True
        mock_api_post.return_value = {
            "ok": True,
            "data": {
                "application_id": str(uuid.uuid4()),
                "pet_id": str(pet_id),
                "pet_name": "Mabel",
                "organization_id": str(uuid.uuid4()),
                "organization_name": "Paws Rescue",
                "organization_location": "Seattle, WA",
                "organization_contact_email": "adopt@paws.example",
                "email_status": "SENT",
                "apply_url": "https://example.org/apply",
                "apply_hint": "Finish the rescue questionnaire.",
                "applicant_message": "We have a fenced yard and lots of time for decompression.",
                "adoption": {
                    "fee": "$225",
                    "requirements": ["Requires a yard", "Good with kids"],
                    "apply_url": "https://example.org/apply",
                    "adoption_url": "https://example.org/adopt",
                    "process_overview": "Complete the rescue questionnaire and schedule a meet-and-greet.",
                    "meet_pets": "Meet pets on weekends by appointment.",
                    "common_application_accepted": True,
                },
                "journey": {
                    "stage": "COMPLETE_RESCUE_FORM",
                    "tone": "action_required",
                    "label": "Finish the rescue's form",
                    "summary": "Woofer tracked your interest, and Paws Rescue still needs its own application before review can really begin.",
                    "primary_action": {
                        "label": "Continue with the rescue",
                        "href": "https://example.org/apply",
                        "external": True,
                    },
                    "checklist": [
                        {
                            "title": "Complete the rescue's application",
                            "body": "Finish the rescue questionnaire.",
                        }
                    ],
                    "supporting_message": "Woofer keeps this application in your history so you can pick back up without losing momentum.",
                },
            },
        }
        mock_api_get.side_effect = [
            profile,
            {
                "ok": True,
                "data": {
                    "items": [
                        {
                            "pet_id": str(uuid.uuid4()),
                            "name": "Juniper",
                            "species": "CAT",
                            "age_group": "ADULT",
                            "size": "S",
                            "ai_description": "Curious and gentle.",
                            "display": {
                                "summary": "Curious and gentle.",
                                "species_label": "Cat",
                                "age_label": "Adult",
                                "size_label": "Small",
                            },
                            "organization": {"name": "Paws Rescue", "location": "Seattle, WA"},
                        },
                        {
                            "pet_id": str(uuid.uuid4()),
                            "name": "Clover",
                            "species": "DOG",
                            "age_group": "YOUNG",
                            "size": "M",
                            "ai_description": "Steady and social.",
                            "display": {
                                "summary": "Steady and social.",
                                "species_label": "Dog",
                                "age_label": "Young",
                                "size_label": "Medium",
                            },
                            "organization": {"name": "Second Chance", "location": "Tacoma, WA"},
                        },
                    ]
                },
            },
        ]

        response = self.client.post(
            f"/pets/{pet_id}/apply/",
            {"message": "We have a fenced yard and lots of time for decompression."},
        )

        self.assertEqual(response.status_code, 200)
        mock_api_post.assert_called_once_with(
            f"/api/v1/pets/{pet_id}/apply",
            {"message": "We have a fenced yard and lots of time for decompression.", "payload": {}},
            request=ANY,
        )
        mock_api_get.assert_has_calls(
            [
                call("/api/v1/profile", request=ANY),
                call("/api/v1/pets", request=ANY, params={"limit": 6, "mode": "best_match"}),
            ]
        )
        self.assertContains(response, "Mabel is now on your tracker")
        self.assertContains(response, "Finish the rescue")
        self.assertContains(response, "Keep a few good options in view")
        self.assertContains(response, "$225")
        self.assertContains(response, "fenced yard and lots of time")
        self.assertContains(response, "Juniper")
        self.assertContains(response, "Clover")
        self.assertContains(response, "Small")
        self.assertContains(response, "Medium")

    @patch("app.views.api_get")
    @patch("app.views.api_post")
    def test_apply_pet_rejects_message_longer_than_1000_chars(self, mock_api_post, mock_api_get):
        pet_id = uuid.uuid4()
        profile = _build_profile()
        profile["data"]["can_apply"] = True
        mock_api_get.side_effect = [
            profile,
            {
                "ok": True,
                "data": {
                    "pet_id": str(pet_id),
                    "name": "Mabel",
                    "apply_hint": "Finish the rescue questionnaire.",
                    "organization": {"name": "Paws Rescue", "location": "Seattle, WA"},
                    "adoption": {
                        "fee": "$225",
                        "requirements": ["Requires a yard"],
                        "apply_url": "https://example.org/apply",
                        "adoption_url": "",
                        "process_overview": "Complete the rescue questionnaire and schedule a meet-and-greet.",
                        "meet_pets": "",
                        "common_application_accepted": False,
                    },
                },
            },
        ]

        response = self.client.post(f"/pets/{pet_id}/apply/", {"message": "x" * 1001})

        self.assertEqual(response.status_code, 400)
        mock_api_post.assert_not_called()
        mock_api_get.assert_has_calls(
            [
                call("/api/v1/profile", request=ANY),
                call(f"/api/v1/pets/{pet_id}", request=ANY),
            ]
        )
        self.assertContains(response, "Keep your note under 1000 characters", status_code=400)

    @patch("app.views.api_get")
    @patch("app.views.api_post")
    def test_apply_pet_shows_verification_gate_when_applications_locked(self, mock_api_post, mock_api_get):
        pet_id = uuid.uuid4()
        profile = _build_profile()
        profile["data"]["can_apply"] = False
        mock_api_get.side_effect = [
            profile,
            {
                "ok": True,
                "data": {
                    "pet_id": str(pet_id),
                    "name": "Mabel",
                    "organization": {"name": "Paws Rescue", "location": "Seattle, WA"},
                    "adoption": {"fee": "$225", "requirements": [], "apply_url": "", "adoption_url": ""},
                },
            },
        ]

        response = self.client.get(f"/pets/{pet_id}/apply/")

        self.assertEqual(response.status_code, 200)
        mock_api_post.assert_not_called()
        self.assertContains(response, "Finish your application-ready profile for Mabel")
        self.assertContains(response, "Finish application-ready profile")

    @patch("app.views.api_get")
    @patch("app.views.api_post")
    def test_apply_pet_shows_quota_gate_when_application_window_is_full(self, mock_api_post, mock_api_get):
        pet_id = uuid.uuid4()
        profile = _build_profile()
        profile["data"].update(
            {
                "application_ready": True,
                "can_apply": False,
                "application_quota": {
                    "tier_code": "application_ready",
                    "tier_label": "Application-ready",
                    "limit": 3,
                    "used": 3,
                    "remaining": 0,
                    "window_days": 30,
                    "is_verified_tier": False,
                    "next_reset_at": "2026-05-18T11:00:00Z",
                },
            }
        )
        mock_api_get.side_effect = [
            profile,
            {
                "ok": True,
                "data": {
                    "pet_id": str(pet_id),
                    "name": "Mabel",
                    "organization": {"name": "Paws Rescue", "location": "Seattle, WA"},
                    "adoption": {"fee": "$225", "requirements": [], "apply_url": "", "adoption_url": ""},
                },
            },
        ]

        response = self.client.get(f"/pets/{pet_id}/apply/")

        self.assertEqual(response.status_code, 200)
        mock_api_post.assert_not_called()
        self.assertContains(response, "You're ready for Mabel once a slot opens")
        self.assertContains(response, "Current application window full")
        self.assertContains(response, "3 of 3 applications")
        self.assertContains(response, "current 30-day window")
        self.assertContains(response, "Woofer Verified raises that limit.")
        self.assertContains(response, "Open Woofer Verified")

    @patch("app.views.api_get")
    def test_applications_renders_dashboard_and_actions(self, mock_api_get):
        mock_api_get.return_value = {
            "ok": True,
            "data": {
                "items": [
                    {
                        "application_id": str(uuid.uuid4()),
                        "pet_id": str(uuid.uuid4()),
                        "pet_name": "Mabel",
                        "organization_name": "Paws Rescue",
                        "organization_location": "Seattle, WA",
                        "organization_contact_email": "adopt@paws.example",
                        "email_status": "SENT",
                        "created_at": "2026-04-11T17:22:00Z",
                        "apply_url": "https://example.org/apply",
                        "apply_hint": "Complete the full organization form.",
                        "applicant_message": "We already have a fenced yard and flexible schedules.",
                        "adoption": {
                            "fee": "$225",
                            "requirements": ["Requires a yard"],
                            "apply_url": "https://example.org/apply",
                            "adoption_url": "https://example.org/adopt",
                            "process_overview": "Complete the rescue questionnaire and schedule a meet-and-greet.",
                            "meet_pets": "",
                            "common_application_accepted": True,
                        },
                        "journey": {
                            "stage": "COMPLETE_RESCUE_FORM",
                            "tone": "action_required",
                            "label": "Finish the rescue's form",
                            "summary": "Woofer tracked your interest, and Paws Rescue still needs its own application before review can really begin.",
                            "primary_action": {
                                "label": "Continue with the rescue",
                                "href": "https://example.org/apply",
                                "external": True,
                            },
                            "checklist": [
                                {"title": "Complete the rescue's application", "body": "Complete the full organization form."},
                            ],
                        },
                    },
                    {
                        "application_id": str(uuid.uuid4()),
                        "pet_id": str(uuid.uuid4()),
                        "pet_name": "Juniper",
                        "organization_name": "Northwest Rescue",
                        "organization_location": "Portland, OR",
                        "organization_contact_email": "hello@northwest.example",
                        "email_status": "SENT",
                        "created_at": "2026-04-10T11:15:00Z",
                        "apply_url": "",
                        "apply_hint": "",
                        "applicant_message": "",
                        "adoption": {
                            "fee": "",
                            "requirements": [],
                            "apply_url": "",
                            "adoption_url": "",
                            "process_overview": "",
                            "meet_pets": "",
                            "common_application_accepted": False,
                        },
                        "journey": {
                            "stage": "WAITING_ON_RESCUE",
                            "tone": "waiting",
                            "label": "Waiting on rescue review",
                            "summary": "Your request is on file with Northwest Rescue. If they want to move forward, they will reach out directly.",
                            "primary_action": None,
                            "checklist": [
                                {"title": "Watch for outreach", "body": "Check email and voicemail for next steps from the rescue."},
                            ],
                        },
                    },
                ]
            },
        }

        response = self.client.get("/applications/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Your applications")
        self.assertContains(response, "action needed")
        self.assertContains(response, "waiting on rescues")
        self.assertContains(response, "Finish the rescue")
        self.assertContains(response, "Waiting on rescue review")
        self.assertContains(response, "Continue with the rescue")
        self.assertContains(response, "hello@northwest.example")
        self.assertContains(response, "$225")
        self.assertContains(response, "fenced yard")


class ListingReviewViewTests(TestCase):
    @patch("app.views.api_get")
    def test_listing_review_renders_queue_and_transitions(self, mock_api_get):
        mock_api_get.return_value = {
            "ok": True,
            "data": {
                "summary": {
                    "total_count": 2,
                    "needs_review_count": 2,
                    "pending_promotion_count": 1,
                    "by_state": {"HELD": 1, "ALT_USAGE": 1},
                    "by_kind": {"INCOMPLETE": 1, "FOSTER_APPEAL": 1},
                },
                "filters": {"publish_state": "HELD", "listing_kind": "", "source": "", "limit": 25},
                "items": [
                    {
                        "listing_id": str(uuid.uuid4()),
                        "source": "RESCUEGROUPS",
                        "external_id": "held-1",
                        "pet_name": "NYMERIA",
                        "publish_state": "HELD",
                        "listing_kind": "INCOMPLETE",
                        "quality_flags": ["EMPTY_DESCRIPTION"],
                        "needs_review": True,
                        "clean_eval_streak": 0,
                        "photo_count": 1,
                        "has_description": False,
                        "last_seen_at": "2026-04-12T09:00:00Z",
                        "updated_at": "2026-04-12T09:05:00Z",
                        "latest_transition": {
                            "transition_kind": "DEMOTED",
                            "note": "Published listing regressed below Woofer's minimum quality bar and was held.",
                            "created_at": "2026-04-12T09:05:00Z",
                        },
                    }
                ],
                "recent_events": [
                    {
                        "event_id": str(uuid.uuid4()),
                        "source": "RESCUEGROUPS",
                        "external_id": "held-1",
                        "transition_kind": "DEMOTED",
                        "decision_source": "INGEST",
                        "from_publish_state": "PUBLISHED",
                        "to_publish_state": "HELD",
                        "to_listing_kind": "INCOMPLETE",
                        "quality_flags": ["EMPTY_DESCRIPTION"],
                        "note": "Published listing regressed below Woofer's minimum quality bar and was held.",
                        "created_at": "2026-04-12T09:05:00Z",
                    }
                ],
            },
        }

        response = self.client.get("/review/listings/?publish_state=HELD")

        self.assertEqual(response.status_code, 200)
        mock_api_get.assert_called_once_with(
            "/api/v1/dashboard/listing-review",
            request=ANY,
            params={"publish_state": "HELD"},
        )
        self.assertContains(response, "Listing Review")
        self.assertContains(response, "NYMERIA")
        self.assertContains(response, "pending promotion")
        self.assertContains(response, "Recent transitions")


class EnrichmentReviewViewTests(TestCase):
    @patch("app.views.api_get")
    def test_enrichment_review_renders_queue_and_statuses(self, mock_api_get):
        mock_api_get.return_value = {
            "ok": True,
            "data": {
                "summary": {
                    "total_count": 2,
                    "pending_count": 1,
                    "approved_count": 1,
                    "rejected_count": 0,
                    "failed_count": 0,
                    "stale_count": 1,
                    "by_asset_type": {
                        "TEXT": {"total_count": 1, "pending_count": 1, "approved_count": 0, "rejected_count": 0, "failed_count": 0, "stale_count": 1},
                        "PHOTO": {"total_count": 1, "pending_count": 0, "approved_count": 1, "rejected_count": 0, "failed_count": 0, "stale_count": 0},
                    },
                },
                "filters": {"asset_type": "TEXT", "review_status": "", "generation_status": "", "stale_only": False, "limit": 25},
                "items": [
                    {
                        "asset_type": "TEXT",
                        "pet_id": str(uuid.uuid4()),
                        "pet_name": "Mabel",
                        "organization_name": "Paws Rescue",
                        "generation_status": "GENERATED",
                        "review_status": "PENDING",
                        "is_stale": True,
                        "generated_at": "2026-04-15T18:00:00Z",
                        "reviewed_at": None,
                        "can_approve": False,
                        "can_reject": True,
                        "preview": {
                            "summary": "Mabel looks calm and steady.",
                            "fit_signals": [{"label": "Gentle routine", "kind": "strength"}],
                        },
                        "error_message": "",
                    }
                ],
            },
        }

        response = self.client.get("/review/enrichment/?asset_type=TEXT")

        self.assertEqual(response.status_code, 200)
        mock_api_get.assert_called_once_with(
            "/api/v1/dashboard/enrichment-review",
            request=ANY,
            params={"asset_type": "TEXT"},
        )
        self.assertContains(response, "Enrichment Review")
        self.assertContains(response, "Mabel")
        self.assertContains(response, "Stale")
        self.assertContains(response, "Needs a fresh generation before approval.")

    @patch("app.views.api_post")
    def test_enrichment_review_action_posts_and_redirects_back(self, mock_api_post):
        pet_id = uuid.uuid4()

        response = self.client.post(
            f"/review/enrichment/text/{pet_id}/approve/",
            {"next": "/review/enrichment/?asset_type=TEXT"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/review/enrichment/?asset_type=TEXT&msg=approved")
        mock_api_post.assert_called_once_with(
            f"/api/v1/dashboard/enrichment-review/text/{pet_id}/approve",
            {},
            request=ANY,
        )


class PetDetailViewTests(TestCase):
    @patch("app.views.api_get")
    def test_pet_detail_shows_remove_when_pet_is_saved(self, mock_api_get):
        pet_id = str(uuid.uuid4())
        profile = _build_profile()
        profile["data"]["can_apply"] = True
        mock_api_get.side_effect = [
            {
                "ok": True,
                "data": {
                    "pet_id": pet_id,
                    "name": "Mabel",
                    "species": "DOG",
                    "age_group": "ADULT",
                    "size": "M",
                    "sex": "F",
                    "photos": [],
                    "raw_description": "",
                    "ai_description": "Calm and affectionate.",
                    "display": {
                        "summary": "Calm and affectionate.",
                        "breed_label": "German Shepherd mix",
                        "facts": [
                            {"label": "Breed", "value": "German Shepherd mix"},
                            {"label": "Age", "value": "Adult"},
                        ],
                        "description_paragraphs": [
                            "Mabel settles in quickly and loves a steady routine."
                        ],
                        "has_rescue_notes": False,
                    },
                    "temperament_tags": ["gentle"],
                    "why_shown": ["LONG_STAY_BOOST"],
                    "organization": {"name": "Paws Rescue", "location": "Seattle, WA"},
                    "apply_url": "https://example.org/apply",
                    "apply_hint": "Expect a foster interview next.",
                    "adoption": {
                        "fee": "$225",
                        "requirements": ["Requires a yard"],
                        "apply_url": "https://example.org/apply",
                        "adoption_url": "https://example.org/adopt",
                        "process_overview": "Complete the rescue questionnaire and schedule a meet-and-greet.",
                        "process_paragraphs": [
                            "Complete the rescue questionnaire and schedule a meet-and-greet.",
                            "Local adoption only with a home visit requirement.",
                        ],
                        "meet_pets": "",
                        "common_application_accepted": True,
                    },
                },
            },
            {"ok": True, "data": {"items": [{"pet": {"pet_id": pet_id}}]}},
            profile,
        ]

        response = self.client.get(f"/pets/{pet_id}/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Unlike")
        self.assertContains(response, "Apply with Woofer")
        self.assertContains(response, "At a glance")
        self.assertContains(response, "About this pet")
        self.assertContains(response, "Application details")
        self.assertContains(response, "Local adoption only with a home visit requirement.")
        self.assertContains(response, "Adoption fee")
        self.assertNotContains(response, "Calm and affectionate.")
        self.assertNotContains(response, "Pass for now")
        self.assertNotContains(response, "Why Woofer surfaced this pet")
        self.assertContains(response, 'class="detail-bullets"')
        self.assertNotContains(response, 'class="fact-item"')

    @patch("app.views.api_get")
    def test_pet_detail_renders_inline_gallery_for_multiple_photos(self, mock_api_get):
        pet_id = str(uuid.uuid4())
        profile = _build_profile()
        profile["data"]["can_apply"] = True
        mock_api_get.side_effect = [
            {
                "ok": True,
                "data": {
                    "pet_id": pet_id,
                    "name": "Mabel",
                    "species": "DOG",
                    "age_group": "ADULT",
                    "size": "M",
                    "sex": "F",
                    "photos": [
                        "https://example.org/mabel-1.jpg",
                        "https://example.org/mabel-2.jpg",
                        "https://example.org/mabel-3.jpg",
                    ],
                    "raw_description": "",
                    "ai_description": "Calm and affectionate.",
                    "display": {
                        "summary": "Calm and affectionate.",
                        "breed_label": "German Shepherd mix",
                        "facts": [{"label": "Breed", "value": "German Shepherd mix"}],
                        "description_paragraphs": [],
                        "has_rescue_notes": False,
                    },
                    "temperament_tags": ["gentle"],
                    "why_shown": ["LONG_STAY_BOOST"],
                    "organization": {"name": "Paws Rescue", "location": "Seattle, WA"},
                    "apply_url": "https://example.org/apply",
                    "apply_hint": "Expect a foster interview next.",
                    "adoption": {
                        "fee": "$225",
                        "requirements": ["Requires a yard"],
                        "apply_url": "https://example.org/apply",
                        "adoption_url": "https://example.org/adopt",
                        "process_overview": "Complete the rescue questionnaire and schedule a meet-and-greet.",
                        "process_paragraphs": ["Complete the rescue questionnaire and schedule a meet-and-greet."],
                        "meet_pets": "",
                        "common_application_accepted": True,
                    },
                },
            },
            {"ok": True, "data": {"items": []}},
            profile,
        ]

        response = self.client.get(f"/pets/{pet_id}/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-gallery')
        self.assertContains(response, "Open larger photo view of Mabel")
        self.assertContains(response, "Photo 1 of 3")
        self.assertContains(response, "Show photo 3 of Mabel")
        self.assertContains(response, "pet_gallery.js")
        self.assertNotContains(response, "noopener noreferrer")

    @patch("app.views.api_get")
    def test_pet_detail_renders_short_profile_note_and_default_process(self, mock_api_get):
        pet_id = str(uuid.uuid4())
        profile = _build_profile()
        profile["data"]["can_apply"] = False
        mock_api_get.side_effect = [
            {
                "ok": True,
                "data": {
                    "pet_id": pet_id,
                    "name": "Nancy",
                    "species": "DOG",
                    "age_group": "SENIOR",
                    "size": "M",
                    "sex": "F",
                    "photos": [],
                    "raw_description": "",
                    "ai_description": "A pup with their own vibe. Ready to meet a new sidekick.",
                    "display": {
                        "summary": "A pup with their own vibe. Ready to meet a new sidekick.",
                        "breed_label": "American Bulldog",
                        "facts": [{"label": "Breed", "value": "American Bulldog"}],
                        "description_paragraphs": [],
                        "detail_note": "This rescue shared a shorter profile for now, so Woofer is leading with the clearest details available.",
                        "has_rescue_notes": False,
                    },
                    "temperament_tags": [],
                    "why_shown": [],
                    "organization": {"name": "Paws Rescue", "location": "Seattle, WA"},
                    "apply_url": "",
                    "apply_hint": "",
                    "adoption": {
                        "fee": "",
                        "requirements": [],
                        "apply_url": "",
                        "adoption_url": "",
                        "process_overview": "Apply through Woofer to let Paws Rescue know you're interested.",
                        "process_paragraphs": [
                            "Apply through Woofer to let Paws Rescue know you're interested.",
                            "The rescue reviews fit and reaches out directly if they want to move forward.",
                            "Woofer keeps the handoff in your application history so it is easy to pick back up.",
                        ],
                        "has_provider_process": False,
                        "meet_pets": "",
                        "common_application_accepted": False,
                    },
                },
            },
            {"ok": True, "data": {"items": []}},
            profile,
        ]

        response = self.client.get(f"/pets/{pet_id}/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "This rescue shared a shorter profile for now")
        self.assertContains(response, "The rescue reviews fit and reaches out directly if they want to move forward.")

    @patch("app.views.api_get")
    def test_pet_detail_unavailable_renders_guided_state(self, mock_api_get):
        pet_id = str(uuid.uuid4())
        mock_api_get.side_effect = WooferAPIError(
            404,
            {
                "ok": False,
                "error": {
                    "code": "NOT_FOUND",
                    "message": "Pet not found.",
                },
                "request_id": "req_pet_404",
            },
        )

        response = self.client.get(f"/pets/{pet_id}/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "This pet isn't available in Woofer right now.")
        self.assertContains(response, "Open likes")
        self.assertNotContains(response, "Pet not found.")


class ApplicationHubViewTests(TestCase):
    @patch("app.views.api_get")
    def test_applications_page_links_to_application_hub(self, mock_api_get):
        mock_api_get.return_value = {
            "ok": True,
            "data": {
                "items": [
                    {
                        "application_id": str(uuid.uuid4()),
                        "pet_id": str(uuid.uuid4()),
                        "pet_name": "Riley",
                        "organization_name": "Paws Rescue",
                        "organization_location": "Los Angeles, CA",
                        "organization_contact_email": "hello@example.org",
                        "email_status": "SENT",
                        "created_at": "2026-04-20T09:00:00Z",
                        "apply_url": "",
                        "apply_hint": "",
                        "applicant_message": "I'd love to meet Riley.",
                        "adoption": {"fee": "$250", "requirements": ["yard"]},
                        "journey": {
                            "label": "Waiting on rescue review",
                            "tone": "waiting",
                            "summary": "Your request is on file with Paws Rescue. Woofer will keep the next steps here.",
                            "checklist": [],
                            "primary_action": None,
                        },
                        "organization_review": {"label": "New"},
                    }
                ]
            },
        }

        response = self.client.get("/applications/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Open application hub")

    @patch("app.views.api_get")
    def test_application_detail_renders_messages_and_payment_request(self, mock_api_get):
        session = self.client.session
        session["woofer_backend_sessionid"] = "session-123"
        session["woofer_backend_account"] = {
            "email": "amy@example.com",
            "first_name": "Amy",
            "last_name": "Rivera",
        }
        session.save()
        application_id = str(uuid.uuid4())
        mock_api_get.return_value = {
            "ok": True,
            "data": {
                "application_id": application_id,
                "pet_id": str(uuid.uuid4()),
                "pet_name": "Riley",
                "organization_name": "Paws Rescue",
                "organization_location": "Los Angeles, CA",
                "organization_contact_email": "hello@example.org",
                "email_status": "SENT",
                "created_at": "2026-04-20T09:00:00Z",
                "journey": {
                    "label": "Payment requested in Woofer",
                    "tone": "action_required",
                    "summary": "Paws Rescue sent a payment request through Woofer.",
                    "checklist": [],
                },
                "organization_review": {"label": "Under Review"},
                "applicant_message": "I'd love to meet Riley.",
                "adoption": {"fee": "$250", "requirements": ["yard"]},
                "messages": [
                    {
                        "message_id": str(uuid.uuid4()),
                        "sender_type": "SYSTEM",
                        "sender_label": "Woofer",
                        "kind": "STATUS_UPDATE",
                        "body": "Woofer sent your application.",
                        "created_at": "2026-04-20T09:00:00Z",
                    },
                    {
                        "message_id": str(uuid.uuid4()),
                        "sender_type": "ORGANIZATION",
                        "sender_label": "Paws Rescue",
                        "kind": "NOTE",
                        "body": "We're excited to keep moving.",
                        "created_at": "2026-04-20T10:00:00Z",
                    },
                ],
                "payment_requests": [
                    {
                        "payment_request_id": str(uuid.uuid4()),
                        "title": "Adoption payment",
                        "instructions": "This covers Riley's adoption fee.",
                        "requested_by_label": "Paws Rescue",
                        "status": "OPEN",
                        "adoption_fee_display": "USD $250.00",
                        "woofer_fee_display": "USD $12.50",
                        "total_display": "USD $262.50",
                        "checkout_ready": True,
                    }
                ],
            },
        }

        response = self.client.get(f"/applications/{application_id}/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Application hub")
        self.assertContains(response, "We&#x27;re excited to keep moving.")
        self.assertContains(response, "Pay through Woofer")
        self.assertContains(response, "USD $262.50")

    @patch("app.views.api_get")
    def test_org_application_portal_renders(self, mock_api_get):
        application_id = str(uuid.uuid4())
        token = "secure-token"
        mock_api_get.return_value = {
            "ok": True,
            "data": {
                "application_id": application_id,
                "pet_name": "Riley",
                "organization_review": {"label": "New"},
                "organization_payouts": {
                    "status": "ACTION_REQUIRED",
                    "label": "More payout details needed",
                    "summary": "Stripe still needs a few details before Woofer can route adoption payments to this rescue.",
                    "cta_label": "Update payout details",
                    "ready_for_payments": False,
                    "payment_requests_enabled": False,
                    "connected_account_id": "acct_connected_123",
                    "requirements": [
                        "Stripe still needs more information before rescue payouts can go live."
                    ],
                },
                "created_at": "2026-04-20T09:00:00Z",
                "email_status": "SENT",
                "applicant_message": "I'd love to meet Riley.",
                "messages": [],
                "handoff": {
                    "adopter": {
                        "first_name": "Amy",
                        "last_name": "Rivera",
                        "email": "amy@example.com",
                        "verification": {
                            "application_ready": True,
                            "woofer_verified": True,
                        },
                    }
                },
            },
        }

        response = self.client.get(f"/applications/respond/{application_id}/{token}/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Woofer organization hub")
        self.assertContains(response, "Message the adopter in Woofer")
        self.assertContains(response, "Woofer payouts")
        self.assertContains(response, "Update payout details")
        self.assertContains(response, "Payment requests stay locked until Woofer payouts are ready.")
        self.assertNotContains(response, "Send payment request")

    @patch("app.views.api_post")
    def test_org_connect_redirect_opens_stripe_onboarding(self, mock_api_post):
        application_id = str(uuid.uuid4())
        token = "secure-token"
        mock_api_post.return_value = {
            "ok": True,
            "data": {
                "onboarding_url": "https://connect.stripe.com/setup/test",
            },
        }

        response = self.client.get(
            f"/applications/respond/{application_id}/{token}/payouts/connect/"
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response["Location"],
            "https://connect.stripe.com/setup/test",
        )
        mock_api_post.assert_called_once_with(
            f"/api/v1/applications/{application_id}/org/{token}/connect/onboarding",
            {},
            include_dev_auth=False,
        )

    @patch("app.views.api_get")
    @patch("app.views.api_post")
    def test_org_application_portal_syncs_payout_state_on_return(self, mock_api_post, mock_api_get):
        application_id = str(uuid.uuid4())
        token = "secure-token"
        mock_api_post.return_value = {
            "ok": True,
            "data": {
                "status": "READY",
                "ready_for_payments": True,
            },
        }
        mock_api_get.return_value = {
            "ok": True,
            "data": {
                "application_id": application_id,
                "pet_name": "Riley",
                "organization_review": {"label": "Under review"},
                "organization_payouts": {
                    "status": "READY",
                    "label": "Woofer payouts ready",
                    "summary": "Woofer can now collect adoption payments and route the rescue share through Stripe.",
                    "cta_label": "Update payout details",
                    "ready_for_payments": True,
                    "payment_requests_enabled": True,
                    "connected_account_id": "acct_connected_123",
                    "requirements": [],
                },
                "created_at": "2026-04-20T09:00:00Z",
                "email_status": "SENT",
                "applicant_message": "I'd love to meet Riley.",
                "messages": [],
                "handoff": {
                    "adopter": {
                        "first_name": "Amy",
                        "last_name": "Rivera",
                        "email": "amy@example.com",
                        "verification": {
                            "application_ready": True,
                            "woofer_verified": True,
                        },
                    }
                },
            },
        }

        response = self.client.get(
            f"/applications/respond/{application_id}/{token}/?connect=return"
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Stripe payout setup was refreshed in Woofer.")
        self.assertContains(response, "Send payment request")
        mock_api_post.assert_called_once_with(
            f"/api/v1/applications/{application_id}/org/{token}/connect/sync",
            {},
            include_dev_auth=False,
        )
