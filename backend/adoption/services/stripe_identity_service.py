from __future__ import annotations

from typing import Any

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from adoption.models import AdopterProfile
from adoption.services.stripe_client_service import StripeClientService
from adoption.services.user_profile_service import UserProfileService


class StripeIdentityService:
    @staticmethod
    def _value(source: Any, key: str, default=None):
        if isinstance(source, dict):
            return source.get(key, default)
        return getattr(source, key, default)

    @staticmethod
    def _stripe_client():
        return StripeClientService.build_client()

    @staticmethod
    def _string_value(value: Any) -> str:
        if value is None:
            return ""
        return str(value).strip()

    @staticmethod
    def _extract_last_error(session: Any) -> str:
        last_error = StripeIdentityService._value(session, "last_error")
        if isinstance(last_error, dict):
            return (
                StripeIdentityService._string_value(last_error.get("reason"))
                or StripeIdentityService._string_value(last_error.get("code"))
                or "Stripe Identity needs another try."
            )
        if last_error is None:
            return ""
        reason = getattr(last_error, "reason", None)
        code = getattr(last_error, "code", None)
        return (
            StripeIdentityService._string_value(reason)
            or StripeIdentityService._string_value(code)
            or "Stripe Identity needs another try."
        )

    @staticmethod
    def _apply_session_to_profile(profile: AdopterProfile, session: Any) -> AdopterProfile:
        status = StripeIdentityService._string_value(
            StripeIdentityService._value(session, "status", "")
        ).lower()
        report_id = StripeIdentityService._string_value(
            StripeIdentityService._value(session, "last_verification_report")
        )
        session_id = StripeIdentityService._string_value(
            StripeIdentityService._value(session, "id", "")
        )
        error_message = StripeIdentityService._extract_last_error(session)

        profile.id_verification_provider = (
            AdopterProfile.IdentityVerificationProvider.STRIPE_IDENTITY
        )
        profile.stripe_identity_verification_session_id = session_id
        profile.stripe_identity_last_verification_report_id = report_id
        profile.id_verification_last_checked_at = timezone.now()

        if status == "verified":
            profile.id_verification_status = AdopterProfile.VerificationStatus.VERIFIED
            profile.id_verification_verified_at = (
                profile.id_verification_verified_at or timezone.now()
            )
            profile.id_verification_last_error = ""
        elif status == "processing":
            profile.id_verification_status = AdopterProfile.VerificationStatus.IN_REVIEW
            profile.id_verification_last_error = ""
        else:
            profile.id_verification_status = AdopterProfile.VerificationStatus.NOT_STARTED
            profile.id_verification_verified_at = None
            profile.id_verification_last_error = (
                error_message or "Stripe Identity needs another try."
            )

        profile.save(
            update_fields=[
                "id_verification_provider",
                "stripe_identity_verification_session_id",
                "stripe_identity_last_verification_report_id",
                "id_verification_status",
                "id_verification_verified_at",
                "id_verification_last_checked_at",
                "id_verification_last_error",
                "updated_at",
            ]
        )
        return profile

    @staticmethod
    def _find_profile_for_session(session: Any) -> AdopterProfile | None:
        session_id = StripeIdentityService._string_value(
            StripeIdentityService._value(session, "id", "")
        )
        metadata = StripeIdentityService._value(session, "metadata", {}) or {}
        profile_user_id = StripeIdentityService._string_value(
            StripeIdentityService._value(metadata, "profile_user_id", "")
        )
        user_id = StripeIdentityService._string_value(
            StripeIdentityService._value(metadata, "user_id", "")
        )

        if session_id:
            profile = AdopterProfile.objects.filter(
                stripe_identity_verification_session_id=session_id
            ).first()
            if profile:
                return profile

        if profile_user_id:
            profile = AdopterProfile.objects.filter(user_id=profile_user_id).first()
            if profile:
                return profile

        if user_id:
            return AdopterProfile.objects.filter(user_id=user_id).first()

        return None

    @staticmethod
    def _assert_identity_prereqs(user) -> AdopterProfile:
        profile = UserProfileService.get_or_create_profile(user)
        required_values = [
            getattr(user, "first_name", ""),
            getattr(user, "last_name", ""),
            getattr(user, "email", ""),
        ]
        if not all(str(value or "").strip() for value in required_values):
            raise ValidationError(
                {
                    "verification": [
                        "Add your first name, last name, and email before starting ID verification."
                    ]
                }
            )
        if profile.verification_payment_status != AdopterProfile.VerificationPaymentStatus.PAID:
            raise ValidationError(
                {
                    "verification": [
                        "Unlock Woofer Verified before starting Stripe Identity."
                    ]
                }
            )
        return profile

    @staticmethod
    def create_identity_verification_session(*, user, return_url: str) -> dict[str, str]:
        profile = StripeIdentityService._assert_identity_prereqs(user)

        try:
            session = StripeIdentityService._stripe_client().v1.identity.verification_sessions.create(
                {
                    "type": "document",
                    "return_url": return_url,
                    "client_reference_id": str(user.id),
                    "provided_details": {
                        "email": getattr(user, "email", "") or None,
                    },
                    "options": {
                        "document": {
                            "require_matching_selfie": True,
                        }
                    },
                    "metadata": {
                        "user_id": str(user.id),
                        "profile_user_id": str(profile.user_id),
                    },
                }
            )
        except Exception as exc:
            raise ValidationError(
                {"verification": ["Woofer could not start Stripe Identity right now."]}
            ) from exc

        profile.id_verification_provider = (
            AdopterProfile.IdentityVerificationProvider.STRIPE_IDENTITY
        )
        profile.stripe_identity_verification_session_id = StripeIdentityService._string_value(
            getattr(session, "id", "")
        )
        profile.stripe_identity_last_verification_report_id = ""
        profile.id_verification_last_error = ""
        profile.id_verification_last_checked_at = timezone.now()
        profile.save(
            update_fields=[
                "id_verification_provider",
                "stripe_identity_verification_session_id",
                "stripe_identity_last_verification_report_id",
                "id_verification_last_error",
                "id_verification_last_checked_at",
                "updated_at",
            ]
        )

        return {
            "verification_session_id": profile.stripe_identity_verification_session_id,
            "verification_url": StripeIdentityService._string_value(
                getattr(session, "url", "")
            ),
            "status": StripeIdentityService._string_value(getattr(session, "status", "")),
        }

    @staticmethod
    def confirm_identity_verification(*, user, session_id: str = "") -> AdopterProfile:
        profile = UserProfileService.get_or_create_profile(user)
        safe_session_id = (
            StripeIdentityService._string_value(session_id)
            or StripeIdentityService._string_value(
                profile.stripe_identity_verification_session_id
            )
        )
        if not safe_session_id:
            raise ValidationError(
                {"verification": ["Start Stripe Identity before trying to confirm it."]}
            )

        try:
            session = StripeIdentityService._stripe_client().v1.identity.verification_sessions.retrieve(
                safe_session_id
            )
        except Exception as exc:
            raise ValidationError(
                {"verification": ["Woofer could not check Stripe Identity right now."]}
            ) from exc

        return StripeIdentityService._apply_session_to_profile(profile, session)

    @staticmethod
    def sync_webhook_session(session: Any) -> AdopterProfile | None:
        profile = StripeIdentityService._find_profile_for_session(session)
        if profile is None:
            return None
        return StripeIdentityService._apply_session_to_profile(profile, session)
