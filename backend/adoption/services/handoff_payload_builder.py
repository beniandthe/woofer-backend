from __future__ import annotations
import json
from typing import Dict, Any

from django.core.serializers.json import DjangoJSONEncoder

from adoption.models import Pet, Organization, AdopterProfile
from adoption.services.application_process_service import ApplicationProcessService
from adoption.services.user_verification_service import UserVerificationService


class HandoffPayloadBuilder:
    """
    v1 canonical handoff payload.
    Must be deterministic + safe to store.
    """

    @staticmethod
    def _json_safe(value: Dict[str, Any]) -> Dict[str, Any]:
        return json.loads(json.dumps(value, cls=DjangoJSONEncoder))

    @staticmethod
    def build(
        *,
        pet: Pet,
        organization: Organization,
        profile: AdopterProfile,
        user,
        application_payload: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        # Preferences are freeform JSON, keep as is
        prefs = profile.preferences or {}
        payload = application_payload or {}
        applicant_message = (payload.get("message") or "").strip()
        verification = UserVerificationService.build_handoff_verification(user, profile)

        payload = {
            "version": "v1",
            "type": "APPLICATION_HANDOFF",
            "pet": {
                "pet_id": str(pet.pet_id),
                "name": pet.name,
                "species": pet.species,
                "age_group": pet.age_group,
                "size": pet.size,
                "apply_url": getattr(pet, "apply_url", "") or "",
                "apply_hint": getattr(pet, "apply_hint", "") or "",
                "adoption": ApplicationProcessService.build_for_pet(pet),
            },
            "organization": {
                "organization_id": str(organization.organization_id),
                "name": organization.name,
                "contact_email": organization.contact_email,
                "location": organization.location,
                "postal_code": getattr(organization, "postal_code", "") or "",
            },
            "adopter": {
                "user_id": str(user.id),
                "username": getattr(user, "username", None),
                "first_name": getattr(user, "first_name", None),
                "last_name": getattr(user, "last_name", None),
                "email": getattr(user, "email", None),
                "phone_number": profile.phone_number,
                "message": applicant_message,
                "profile_snapshot": {
                    "display_name": profile.display_name,
                    "profile_headline": profile.profile_headline,
                    "bio": profile.bio,
                    "hometown_label": profile.hometown_label,
                    "home_type": profile.home_type,
                    "housing_status": profile.housing_status,
                    "has_kids": profile.has_kids,
                    "has_dogs": profile.has_dogs,
                    "has_cats": profile.has_cats,
                    "has_fenced_yard": profile.has_fenced_yard,
                    "address_line_1": profile.address_line_1,
                    "address_line_2": profile.address_line_2,
                    "city": profile.city,
                    "state_region": profile.state_region,
                    "activity_level": profile.activity_level,
                    "experience_level": profile.experience_level,
                    "work_schedule": profile.work_schedule,
                    "primary_caregiver_name": profile.primary_caregiver_name,
                    "secondary_caregiver_name": profile.secondary_caregiver_name,
                    "past_pets_summary": profile.past_pets_summary,
                    # keep preferences stable & explicit
                    "preferences": prefs,
                    # if present in serializer/model
                    "home_postal_code": getattr(profile, "home_postal_code", "") or "",
                },
                "verification": verification,
                "payment_snapshot": {
                    "woofer_verified_payment_status": profile.verification_payment_status,
                },
            },
            "application": {
                "message": applicant_message,
                "payload": payload,
            },
            "disclaimer": {
                "application_is_not_approval": True,
                "organization_will_contact_adopter": True,
            },
        }
        return HandoffPayloadBuilder._json_safe(payload)
