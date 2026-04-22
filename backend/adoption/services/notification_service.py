import logging
from django.conf import settings
from adoption.models import Interest, Application
from django.utils import timezone
from adoption.services.application_hub_service import ApplicationHubService
from adoption.services.application_review_service import ApplicationReviewService

logger = logging.getLogger(__name__)

class NotificationService:
    """
    v0 stub.
    For MVP: "send" means log a payload and mark notification_status.
    Must never raise to caller, failures should be recorded.
    """

    @staticmethod
    def notify_interest_created(interest: Interest) -> None:
        try:
            if not getattr(settings, "WOOFER_NOTIFICATIONS_ENABLED", True):
                return
            
            if getattr(settings, "WOOFER_NOTIFICATIONS_FORCE_FAIL", False):
                raise RuntimeError("Forced notification failure (test)")
            pet = interest.pet
            org = pet.organization
            user = interest.user

            payload = {
                "type": "INTEREST_CREATED",
                "interest_id": str(interest.interest_id),
                "pet_id": str(pet.pet_id),
                "pet_name": pet.name,
                "organization_id": str(org.organization_id),
                "organization_name": org.name,
                "organization_contact_email": org.contact_email,
                "user_id": str(user.id),
                "username": getattr(user, "username", None),
                "user_email": getattr(user, "email", None),
            }

            logger.info("WooferNotificationStub %s", payload)

            Interest.objects.filter(pk=interest.pk).update(
                notification_status=Interest.NotificationStatus.SENT,
                notification_attempted_at=timezone.now(),
            )
        except Exception as e:
            logger.exception("Notification stub failed for interest_id=%s", interest.interest_id)
            Interest.objects.filter(pk=interest.pk).update(
                notification_status=Interest.NotificationStatus.FAILED,
                notification_attempted_at=timezone.now(),
            )
            return
        
    @staticmethod
    def notify_application_created(app: Application) -> None:
        try:
            if getattr(settings, "WOOFER_NOTIFICATIONS_FORCE_FAIL", False):
                raise RuntimeError("Forced notification failure (test)")

            pet = app.pet
            org = pet.organization
            user = app.user
            display_name = (
                (user.get_full_name() or "").strip()
                or getattr(user, "username", None)
                or "An adopter"
            )
            applicant_message = (app.payload or {}).get("message", "")
            seen_url = ApplicationReviewService.build_action_url(app, "seen")
            under_review_url = ApplicationReviewService.build_action_url(app, "under-review")
            portal_url = ApplicationHubService.build_organization_portal_url(app)

            payload = dict(app.payload or {})
            payload["application_id"] = str(app.application_id)
            payload["email_status"] = app.email_status
            payload["handoff_payload"] = app.handoff_payload
            payload["email_subject"] = f"{display_name} wants to adopt {pet.name} through Woofer"
            payload["organization_actions"] = {
                "seen_url": seen_url,
                "under_review_url": under_review_url,
                "portal_url": portal_url,
            }
            payload["email_body"] = (
                f"{display_name} wants to adopt {pet.name} through Woofer.\n\n"
                f"Organization: {org.name}\n"
                f"Applicant email: {getattr(user, 'email', '') or 'Not provided'}\n\n"
                f"Applicant message:\n{applicant_message or 'No personal note provided.'}"
                f"\n\nOpen the Woofer application hub:\n{portal_url}"
                f"\n\nMark this application as seen:\n{seen_url}"
                f"\n\nMark this application as under review:\n{under_review_url}"
            )
            logger.info("WooferApplicationEmailStub %s", payload)

            app.email_status = Application.EmailStatus.SENT
            app.save(update_fields=["email_status"])

        except Exception:
            logger.exception(
                "Application notification failed for application_id=%s",
                app.application_id,
            )
            app.email_status = Application.EmailStatus.FAILED
            app.save(update_fields=["email_status"])
            return
