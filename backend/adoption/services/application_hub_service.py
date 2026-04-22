from __future__ import annotations

from django.conf import settings
from django.http import Http404
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from adoption.models import Application, ApplicationMessage


class ApplicationHubService:
    @staticmethod
    def _base_queryset():
        return Application.objects.select_related(
            "pet",
            "organization",
            "user",
            "pet__risk",
            "pet__ai_enrichment",
        ).prefetch_related("messages", "payment_requests")

    @staticmethod
    def get_user_application(*, user, application_id) -> Application:
        try:
            return ApplicationHubService._base_queryset().get(
                application_id=application_id,
                user=user,
            )
        except Application.DoesNotExist as exc:
            raise NotFound("Application not found.") from exc

    @staticmethod
    def get_org_application(*, application_id, token: str) -> Application:
        safe_token = str(token or "").strip()
        if not safe_token:
            raise Http404("That Woofer organization link is invalid.")

        try:
            return ApplicationHubService._base_queryset().get(
                application_id=application_id,
                organization_access_token=safe_token,
            )
        except Application.DoesNotExist as exc:
            raise Http404("That Woofer organization link is invalid.") from exc

    @staticmethod
    def build_organization_portal_url(application: Application) -> str:
        base = str(
            getattr(settings, "WOOFER_PUBLIC_WEB_BASE_URL", "http://127.0.0.1:8001")
            or "http://127.0.0.1:8001"
        ).rstrip("/")
        return (
            f"{base}/applications/respond/{application.application_id}/"
            f"{application.organization_access_token}/"
        )

    @staticmethod
    def _validated_body(body: str, *, max_length: int = 2000) -> str:
        message = str(body or "").strip()
        if not message:
            raise ValidationError({"body": ["Add a message before sending it through Woofer."]})
        if len(message) > max_length:
            raise ValidationError(
                {"body": [f"Keep messages under {max_length} characters so the thread stays easy to review."]}
            )
        return message

    @staticmethod
    def create_message(
        *,
        application: Application,
        sender_type: str,
        body: str,
        sender_label: str = "",
        kind: str = ApplicationMessage.Kind.NOTE,
        metadata: dict | None = None,
    ) -> ApplicationMessage:
        return ApplicationMessage.objects.create(
            application=application,
            sender_type=sender_type,
            sender_label=str(sender_label or "").strip(),
            kind=kind,
            body=ApplicationHubService._validated_body(body),
            metadata=metadata or {},
        )

    @staticmethod
    def create_system_message(
        *,
        application: Application,
        body: str,
        kind: str = ApplicationMessage.Kind.STATUS_UPDATE,
        metadata: dict | None = None,
    ) -> ApplicationMessage:
        return ApplicationHubService.create_message(
            application=application,
            sender_type=ApplicationMessage.SenderType.SYSTEM,
            sender_label="Woofer",
            body=body,
            kind=kind,
            metadata=metadata,
        )

    @staticmethod
    def create_adopter_message(*, user, application_id, body: str) -> ApplicationMessage:
        application = ApplicationHubService.get_user_application(
            user=user,
            application_id=application_id,
        )
        sender_label = (
            (user.get_full_name() or "").strip()
            or getattr(user, "username", "")
            or "Adopter"
        )
        return ApplicationHubService.create_message(
            application=application,
            sender_type=ApplicationMessage.SenderType.ADOPTER,
            sender_label=sender_label,
            body=body,
        )

    @staticmethod
    def create_organization_message(*, application_id, token: str, body: str) -> ApplicationMessage:
        application = ApplicationHubService.get_org_application(
            application_id=application_id,
            token=token,
        )
        sender_label = application.organization.name or "Organization"
        return ApplicationHubService.create_message(
            application=application,
            sender_type=ApplicationMessage.SenderType.ORGANIZATION,
            sender_label=sender_label,
            body=body,
        )

    @staticmethod
    def set_review_status(
        *,
        application: Application,
        status: str,
        actor_label: str,
    ) -> Application:
        safe_status = str(status or "").strip().upper()
        valid_statuses = {
            Application.OrganizationReviewStatus.NEW,
            Application.OrganizationReviewStatus.SEEN,
            Application.OrganizationReviewStatus.UNDER_REVIEW,
        }
        if safe_status not in valid_statuses:
            raise ValidationError({"status": ["Unknown application review status."]})

        changed = application.organization_review_status != safe_status
        application.organization_review_status = safe_status
        application.organization_reviewed_at = timezone.now()
        application.save(update_fields=["organization_review_status", "organization_reviewed_at"])

        if changed:
            friendly = safe_status.replace("_", " ").title()
            ApplicationHubService.create_system_message(
                application=application,
                body=f"{actor_label} marked this application as {friendly}.",
                metadata={"organization_review_status": safe_status},
            )

        return application

    @staticmethod
    def set_review_status_for_org(*, application_id, token: str, status: str) -> Application:
        application = ApplicationHubService.get_org_application(
            application_id=application_id,
            token=token,
        )
        actor_label = application.organization.name or "The organization"
        return ApplicationHubService.set_review_status(
            application=application,
            status=status,
            actor_label=actor_label,
        )
