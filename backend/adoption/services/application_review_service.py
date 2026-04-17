from django.conf import settings
from django.http import Http404
from django.utils import timezone

from adoption.models import Application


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
            application.organization_review_status = Application.OrganizationReviewStatus.SEEN
        elif normalized_action == "under-review":
            application.organization_review_status = Application.OrganizationReviewStatus.UNDER_REVIEW
        else:
            raise Http404("Unknown review action.")

        application.organization_reviewed_at = timezone.now()
        application.save(update_fields=["organization_review_status", "organization_reviewed_at"])
        return application
