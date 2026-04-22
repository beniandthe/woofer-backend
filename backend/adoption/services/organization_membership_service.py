from __future__ import annotations

import uuid
from typing import Any

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Case, IntegerField, Value, When
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from adoption.models import ApplicationMessage, ApplicationPaymentRequest, Organization, OrganizationMembership, Pet
from adoption.services.organization_connect_service import OrganizationConnectService


User = get_user_model()


class OrganizationMembershipService:
    DIRECT_SOURCE = "WOOFER_ORG"

    @staticmethod
    def _match_existing_organization(*, organization_name: str, email: str) -> tuple[Organization | None, str]:
        normalized_name = str(organization_name or "").strip()
        normalized_email = str(email or "").strip().lower()
        if normalized_email:
            organization = (
                Organization.objects.filter(contact_email__iexact=normalized_email)
                .order_by("created_at")
                .first()
            )
            if organization is not None:
                return organization, "contact_email"

        if normalized_name:
            name_matches = Organization.objects.filter(name__iexact=normalized_name).order_by("created_at")
            if name_matches.count() == 1:
                return name_matches.first(), "name"
        return None, ""

    @staticmethod
    def _create_direct_organization(
        *,
        organization_name: str,
        email: str,
        website_url: str,
        location: str,
    ) -> Organization:
        return Organization.objects.create(
            source=OrganizationMembershipService.DIRECT_SOURCE,
            source_org_id=uuid.uuid4().hex,
            name=str(organization_name or "").strip() or "Woofer organization",
            contact_email=str(email or "").strip().lower() or None,
            location=str(location or "").strip(),
            adoption_url=str(website_url or "").strip(),
            is_active=True,
        )

    @staticmethod
    def _initial_membership_state(
        organization: Organization,
        *,
        match_method: str,
    ) -> tuple[str, str, timezone.datetime | None]:
        if match_method == "contact_email":
            return (
                OrganizationMembership.Status.ACTIVE,
                "Matched an existing Woofer organization contact email.",
                timezone.now(),
            )
        if match_method == "name" and organization.pets.exists():
            return (
                OrganizationMembership.Status.ACTIVE,
                "Matched an existing Woofer rescue record for beta access.",
                timezone.now(),
            )
        return (
            OrganizationMembership.Status.PENDING,
            "Woofer is reviewing this organization before full org-side access goes live.",
            None,
        )

    @staticmethod
    @transaction.atomic
    def signup_owner_account(
        *,
        first_name: str,
        last_name: str,
        email: str,
        password: str,
        organization_name: str,
        website_url: str = "",
        location: str = "",
    ) -> OrganizationMembership:
        normalized_email = str(email or "").strip().lower()
        organization, match_method = OrganizationMembershipService._match_existing_organization(
            organization_name=organization_name,
            email=normalized_email,
        )
        if organization is None:
            organization = OrganizationMembershipService._create_direct_organization(
                organization_name=organization_name,
                email=normalized_email,
                website_url=website_url,
                location=location,
            )

        user = User.objects.create_user(
            username=normalized_email,
            email=normalized_email,
            first_name=str(first_name or "").strip(),
            last_name=str(last_name or "").strip(),
            password=password,
        )

        status, approval_note, verified_at = OrganizationMembershipService._initial_membership_state(
            organization,
            match_method=match_method,
        )

        membership = OrganizationMembership.objects.create(
            organization=organization,
            user=user,
            role=OrganizationMembership.Role.OWNER,
            status=status,
            title="Organization owner",
            approval_note=approval_note,
            verified_at=verified_at,
        )
        return membership

    @staticmethod
    def memberships_for_user(user) -> list[OrganizationMembership]:
        if user is None or not getattr(user, "is_authenticated", False):
            return []
        return list(
            OrganizationMembership.objects.select_related("organization")
            .filter(user=user)
            .exclude(status=OrganizationMembership.Status.SUSPENDED)
            .annotate(
                status_rank=Case(
                    When(status=OrganizationMembership.Status.ACTIVE, then=Value(0)),
                    default=Value(1),
                    output_field=IntegerField(),
                )
            )
            .order_by(
                "status_rank",
                "created_at",
            )
        )

    @staticmethod
    def primary_membership_for_user(user) -> OrganizationMembership:
        memberships = OrganizationMembershipService.memberships_for_user(user)
        if memberships:
            return memberships[0]
        raise PermissionDenied("This account does not have a Woofer organization workspace yet.")

    @staticmethod
    def build_dashboard_for_user(user) -> dict[str, Any]:
        membership = OrganizationMembershipService.primary_membership_for_user(user)
        organization = membership.organization
        applications = organization.applications.select_related("user", "pet").order_by("-created_at")
        payment_requests = ApplicationPaymentRequest.objects.filter(application__organization=organization)

        applicant_message_count = ApplicationMessage.objects.filter(
            application__organization=organization,
            sender_type=ApplicationMessage.SenderType.ADOPTER,
        ).count()

        recent_applications = []
        for application in applications[:5]:
            handoff = application.handoff_payload or {}
            adopter = handoff.get("adopter", {}) or {}
            applicant_name = " ".join(
                part.strip()
                for part in [
                    str(adopter.get("first_name") or "").strip(),
                    str(adopter.get("last_name") or "").strip(),
                ]
                if part and part.strip()
            ).strip()
            if not applicant_name:
                applicant_name = (
                    getattr(application.user, "get_full_name", lambda: "")().strip()
                    or getattr(application.user, "email", "")
                )

            recent_applications.append(
                {
                    "application_id": str(application.application_id),
                    "pet_name": application.pet.name,
                    "applicant_name": applicant_name,
                    "review_status": application.organization_review_status,
                    "created_at": application.created_at,
                }
            )

        return {
            "organization": {
                "organization_id": str(organization.organization_id),
                "name": organization.name,
                "contact_email": organization.contact_email,
                "location": organization.location,
                "website_url": organization.adoption_url,
                "source": organization.source,
                "has_imported_pets": organization.pets.exists(),
            },
            "membership": {
                "membership_id": str(membership.membership_id),
                "role": membership.role,
                "status": membership.status,
                "title": membership.title,
                "approval_note": membership.approval_note,
                "verified_at": membership.verified_at,
            },
            "counts": {
                "active_pets": organization.pets.filter(
                    status=Pet.Status.ACTIVE,
                    publish_state=Pet.PublishState.PUBLISHED,
                ).count(),
                "all_pets": organization.pets.count(),
                "applications": applications.count(),
                "recent_applications": len(recent_applications),
                "applicant_messages": applicant_message_count,
                "open_payment_requests": payment_requests.filter(
                    status=ApplicationPaymentRequest.Status.OPEN
                ).count(),
            },
            "payouts": OrganizationConnectService.build_portal_state(organization),
            "recent_applications": recent_applications,
        }
