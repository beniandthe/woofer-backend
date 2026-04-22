from django.conf import settings
from django.http import Http404

from adoption.models import Application
from adoption.services.application_hub_service import ApplicationHubService


class ApplicationReviewService:
    @staticmethod
    def build_action_url(application: Application, action: str) -> str:
        base = getattr(settings, "WOOFER_PUBLIC_API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
        return (
            f"{base}/api/v1/applications/{application.application_id}/"
            f"review/{action}"
        )

    @staticmethod
    def mark_review(*, application_id, action: str) -> Application:
        try:
            application = Application.objects.get(application_id=application_id)
        except Application.DoesNotExist as exc:
            raise Http404("Application review link is invalid.") from exc

        normalized_action = str(action or "").strip().lower()
        if normalized_action == "seen":
            status = Application.OrganizationReviewStatus.SEEN
        elif normalized_action == "under-review":
            status = Application.OrganizationReviewStatus.UNDER_REVIEW
        else:
            raise Http404("Unknown review action.")

        return ApplicationHubService.set_review_status(
            application=application,
            status=status,
            actor_label=application.organization.name or "The organization",
        )
