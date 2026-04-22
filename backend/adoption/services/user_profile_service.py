from adoption.models import AdopterProfile

class UserProfileService:
    ALLOWED_FIELDS = {
        "home_type",
        "housing_status",
        "has_kids",
        "has_dogs",
        "has_cats",
        "display_name",
        "profile_headline",
        "bio",
        "hometown_label",
        "has_fenced_yard",
        "past_pets_summary",
        "primary_caregiver_name",
        "secondary_caregiver_name",
        "phone_number",
        "address_line_1",
        "address_line_2",
        "city",
        "state_region",
        "home_postal_code",
        "work_schedule",
        "activity_level",
        "experience_level",
        "notify_new_matches",
        "notify_application_updates",
        "notify_liked_pet_updates",
        "notify_woofer_tips",
        "default_feed_mode",
        "play_landing_intro",
        "reduced_motion",
        "preferences",
    }

    @staticmethod
    def get_or_create_profile(user) -> AdopterProfile:
        profile, _ = AdopterProfile.objects.get_or_create(user=user)
        return profile

    @staticmethod
    def update_profile(user, payload: dict) -> AdopterProfile:
        profile = UserProfileService.get_or_create_profile(user)

        for k, v in (payload or {}).items():
            if k in UserProfileService.ALLOWED_FIELDS:
                setattr(profile, k, v)

        profile.save()
        return profile
