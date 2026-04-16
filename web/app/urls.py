from django.urls import path
from . import views

urlpatterns = [
    path("", views.landing, name="landing"),
    path("login/", views.login_view, name="login"),
    path("signup/", views.signup_view, name="signup"),
    path("account/setup/", views.account_setup, name="account_setup"),
    path("logout/", views.logout_view, name="logout"),
    path("app/", views.home, name="home"),
    path("app/feed/page/", views.home_feed_page, name="home_feed_page"),
    path("likes/", views.likes, name="likes"),
    path("pets/<uuid:pet_id>/like/", views.like_pet, name="like_pet"),
    path("pets/<uuid:pet_id>/unlike/", views.unlike_pet, name="unlike_pet"),
    path("pets/<uuid:pet_id>/apply/", views.apply_pet, name="pet_apply"),
    path("profile/", views.profile, name="profile"),
    path("applications/", views.applications, name="applications"),
    path("review/listings/", views.listing_review, name="listing_review"),
    path("review/enrichment/", views.enrichment_review, name="enrichment_review"),
    path(
        "review/enrichment/<str:asset_type>/<uuid:pet_id>/<str:action>/",
        views.enrichment_review_action,
        name="enrichment_review_action",
    ),
    path("compare/", views.compare_pets, name="compare_pets"),
    path("shortlist/", views.shortlist, name="shortlist"),
    path("interests/", views.interests, name="interests"),
    path("pets/<uuid:pet_id>/", views.pet_detail, name="pet_detail"),
    path("foster/", views.foster, name="foster"),
    path("learn/", views.learn, name="learn"),
    path("stories/", views.stories, name="stories"),
    path("community/", views.community, name="community"),
]
