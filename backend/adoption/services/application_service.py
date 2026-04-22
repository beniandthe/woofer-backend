from django.db import transaction, IntegrityError
from rest_framework.exceptions import ValidationError, NotFound

from adoption.models import Application, Pet
from adoption.services.application_hub_service import ApplicationHubService
from adoption.services.application_limit_service import ApplicationLimitService
from adoption.services.notification_service import NotificationService
from adoption.services.handoff_payload_builder import HandoffPayloadBuilder
from adoption.services.user_verification_service import UserVerificationService


class ApplicationService:
    @staticmethod
    def list_applications(user):
        return Application.objects.for_user_list(user)

    @staticmethod
    def create_application(user, pet_id, payload: dict, organization_id=None) -> Application:
        payload = dict(payload or {})

        try:
            pet = Pet.objects.publicly_visible().with_card_context().get(pet_id=pet_id)
        except Pet.DoesNotExist:
            raise NotFound("Pet not found")

        # Optional safety check keeps mismatch test valid
        if organization_id is not None:
            if str(pet.organization.organization_id) != str(organization_id):
                raise ValidationError({"organization_id": ["does not match pet.organization"]})

        # Applying is gated behind a complete profile + home packet so rescues only get serious handoffs.
        profile = UserVerificationService.assert_can_apply(user)
        existing_application = Application.objects.filter(user=user, pet=pet).first()
        if existing_application is None:
            ApplicationLimitService.assert_can_submit_new_application(user, profile)
        profile_snapshot = {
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
            "activity_level": profile.activity_level,
            "experience_level": profile.experience_level,
            "work_schedule": profile.work_schedule,
            "primary_caregiver_name": profile.primary_caregiver_name,
            "secondary_caregiver_name": profile.secondary_caregiver_name,
            "past_pets_summary": profile.past_pets_summary,
            "preferences": profile.preferences or {},
            "home_postal_code": getattr(profile, "home_postal_code", "") or "",
        }

        handoff_payload = HandoffPayloadBuilder.build(
            pet=pet,
            organization=pet.organization,
            profile=profile,
            user=user,
            application_payload=payload,
        )

        # Create idempotent inside transaction
        created_new = False
        try:
            with transaction.atomic():
                app = Application.objects.create(
                    user=user,
                    pet=pet,
                    organization=pet.organization,
                    payload=payload,
                    profile_snapshot=profile_snapshot,
                    handoff_payload=handoff_payload,
                )
                created_new = True
        except IntegrityError:
            app = Application.objects.with_list_context().get(user=user, pet=pet)
            fields_to_update = []
            if app.payload != payload:
                app.payload = payload
                fields_to_update.append("payload")
            if app.profile_snapshot != profile_snapshot:
                app.profile_snapshot = profile_snapshot
                fields_to_update.append("profile_snapshot")
            if app.handoff_payload != handoff_payload:
                app.handoff_payload = handoff_payload
                fields_to_update.append("handoff_payload")
            if fields_to_update:
                app.save(update_fields=fields_to_update)

        if created_new:
            ApplicationHubService.create_system_message(
                application=app,
                body=(
                    f"Woofer sent your application for {pet.name} to {pet.organization.name}. "
                    "Any rescue updates that happen inside Woofer will stay here."
                ),
            )

        # notify AFTER transaction so side effects aren't tied to rollback
        NotificationService.notify_application_created(app)
        return app

