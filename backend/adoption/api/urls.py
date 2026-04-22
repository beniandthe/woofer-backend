from django.urls import path
from adoption.api.views.me import MeView
from adoption.api.views.profile import ProfileView
from adoption.api.views.pets_feed import PetsFeedView
from adoption.api.views.pets_detail import PetDetailView
from adoption.api.views.pets_compare import PetsCompareView
from adoption.api.views.home_dashboard import HomeDashboardView
from adoption.api.views.enrichment_review import EnrichmentReviewActionView, EnrichmentReviewView
from adoption.api.views.listing_review import ListingReviewView
from adoption.api.views.interests_create import PetInterestCreateView
from adoption.api.views.interests_list import InterestsListView
from adoption.api.views.applications_list import ApplicationsListView
from adoption.api.views.auth import AuthLoginView, AuthLogoutView, AuthSignupView
from adoption.api.views.org_auth import OrgAuthLoginView, OrgAuthSignupView, OrgDashboardView
from adoption.api.views.pet_apply import PetApplyCreateView
from adoption.api.views.application_review import ApplicationReviewActionView
from adoption.api.views.application_hub import (
    ApplicationDetailView,
    ApplicationMessageCreateView,
    ApplicationPaymentConfirmView,
    ApplicationPaymentRequestCheckoutView,
    OrganizationConnectOnboardingView,
    OrganizationConnectSyncView,
    OrganizationApplicationHubView,
    OrganizationApplicationMessageCreateView,
    OrganizationApplicationPaymentRequestCreateView,
    OrganizationApplicationReviewUpdateView,
)
from adoption.api.views.profile_verification import (
    ProfileVerificationAssetDeleteView,
    ProfileIdentityVerificationConfirmView,
    ProfileIdentityVerificationStartView,
    ProfileFullVerificationSubmitView,
    ProfileIdentityVerificationSubmitView,
    ProfileVerificationAssetUploadView,
)
from adoption.api.views.payments import (
    CheckoutConfirmView,
    DonationCheckoutView,
    FullVerificationCheckoutView,
    PaymentPlanCatalogView,
)
from adoption.api.views.stripe_webhooks import StripeWebhookView



urlpatterns = [
    path("auth/signup", AuthSignupView.as_view(), name="v1-auth-signup"),
    path("auth/login", AuthLoginView.as_view(), name="v1-auth-login"),
    path("auth/logout", AuthLogoutView.as_view(), name="v1-auth-logout"),
    path("org-auth/signup", OrgAuthSignupView.as_view(), name="v1-org-auth-signup"),
    path("org-auth/login", OrgAuthLoginView.as_view(), name="v1-org-auth-login"),
    path("org/dashboard", OrgDashboardView.as_view(), name="v1-org-dashboard"),
    path("me", MeView.as_view(), name="v1-me"),
    path("profile", ProfileView.as_view(), name="v1-profile"),
    path("profile/verification-assets", ProfileVerificationAssetUploadView.as_view(), name="v1-profile-verification-assets"),
    path("profile/verification-assets/<uuid:asset_id>", ProfileVerificationAssetDeleteView.as_view(), name="v1-profile-verification-assets-delete"),
    path("profile/verification/id/start", ProfileIdentityVerificationStartView.as_view(), name="v1-profile-verification-id-start"),
    path("profile/verification/id/confirm", ProfileIdentityVerificationConfirmView.as_view(), name="v1-profile-verification-id-confirm"),
    path("profile/verification/id-submit", ProfileIdentityVerificationSubmitView.as_view(), name="v1-profile-verification-id-submit"),
    path("profile/verification/full-submit", ProfileFullVerificationSubmitView.as_view(), name="v1-profile-verification-full-submit"),
    path("payments/plans", PaymentPlanCatalogView.as_view(), name="v1-payment-plan-catalog"),
    path("payments/full-verification/checkout", FullVerificationCheckoutView.as_view(), name="v1-payments-full-verification-checkout"),
    path("payments/donations/checkout", DonationCheckoutView.as_view(), name="v1-payments-donations-checkout"),
    path("payments/confirm", CheckoutConfirmView.as_view(), name="v1-payments-confirm"),
    path("stripe/webhook", StripeWebhookView.as_view(), name="v1-stripe-webhook"),
    path("dashboard/home", HomeDashboardView.as_view(), name="v1-home-dashboard"),
    path("dashboard/listing-review", ListingReviewView.as_view(), name="v1-listing-review"),
    path("dashboard/enrichment-review", EnrichmentReviewView.as_view(), name="v1-enrichment-review"),
    path(
        "dashboard/enrichment-review/<str:asset_type>/<uuid:pet_id>/<str:action>",
        EnrichmentReviewActionView.as_view(),
        name="v1-enrichment-review-action",
    ),
    path("pets", PetsFeedView.as_view(), name="v1-pets-feed"),
    path("pets/<uuid:pet_id>", PetDetailView.as_view(), name="v1-pets-detail"),
    path("pets/compare", PetsCompareView.as_view(), name="v1-pets-compare"),
    path("pets/<uuid:pet_id>/interest", PetInterestCreateView.as_view(), name="v1-pets-interest-create"),
    path("interests", InterestsListView.as_view(), name="v1-interests-list"),
    path("pets/<uuid:pet_id>/apply", PetApplyCreateView.as_view(), name="v1-pets-apply"),
    path("applications", ApplicationsListView.as_view()),
    path(
        "applications/<uuid:application_id>",
        ApplicationDetailView.as_view(),
        name="v1-applications-detail",
    ),
    path(
        "applications/<uuid:application_id>/messages",
        ApplicationMessageCreateView.as_view(),
        name="v1-applications-messages",
    ),
    path(
        "applications/payment-requests/<uuid:payment_request_id>/checkout",
        ApplicationPaymentRequestCheckoutView.as_view(),
        name="v1-application-payment-request-checkout",
    ),
    path(
        "applications/payments/confirm",
        ApplicationPaymentConfirmView.as_view(),
        name="v1-application-payments-confirm",
    ),
    path(
        "applications/<uuid:application_id>/org/<str:token>",
        OrganizationApplicationHubView.as_view(),
        name="v1-applications-org-hub",
    ),
    path(
        "applications/<uuid:application_id>/org/<str:token>/messages",
        OrganizationApplicationMessageCreateView.as_view(),
        name="v1-applications-org-messages",
    ),
    path(
        "applications/<uuid:application_id>/org/<str:token>/review",
        OrganizationApplicationReviewUpdateView.as_view(),
        name="v1-applications-org-review",
    ),
    path(
        "applications/<uuid:application_id>/org/<str:token>/payment-requests",
        OrganizationApplicationPaymentRequestCreateView.as_view(),
        name="v1-applications-org-payment-requests",
    ),
    path(
        "applications/<uuid:application_id>/org/<str:token>/connect/onboarding",
        OrganizationConnectOnboardingView.as_view(),
        name="v1-applications-org-connect-onboarding",
    ),
    path(
        "applications/<uuid:application_id>/org/<str:token>/connect/sync",
        OrganizationConnectSyncView.as_view(),
        name="v1-applications-org-connect-sync",
    ),
    path(
        "applications/<uuid:application_id>/review/<str:action>",
        ApplicationReviewActionView.as_view(),
        name="v1-application-review-action",
    ),
]

