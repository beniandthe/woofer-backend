from __future__ import annotations

from django.conf import settings
from rest_framework import serializers

from adoption.models import AdopterProfile, AdopterVerificationAsset
from adoption.services.application_limit_service import ApplicationLimitService
from adoption.services.user_profile_service import UserProfileService


class UserVerificationService:
    MAX_UPLOAD_BYTES = 10 * 1024 * 1024
    SINGLE_ASSET_KINDS = {
        AdopterVerificationAsset.Kind.ID_DOCUMENT,
        AdopterVerificationAsset.Kind.RESIDENCE_PROOF,
    }

    @staticmethod
    def _profile_readiness(user, profile: AdopterProfile) -> bool:
        required_values = [
            user.first_name,
            user.last_name,
            user.email,
            profile.phone_number,
            profile.address_line_1,
            profile.city,
            profile.state_region,
            profile.home_postal_code,
        ]
        required_choices = [
            profile.housing_status and profile.housing_status != AdopterProfile.HousingStatus.OTHER,
            profile.work_schedule and profile.work_schedule != AdopterProfile.WorkSchedule.OTHER,
        ]
        return all(required_values) and all(required_choices)

    @staticmethod
    def _asset_queryset(profile: AdopterProfile, *, kind: str | None = None):
        qs = AdopterVerificationAsset.objects.filter(profile=profile).order_by("-uploaded_at")
        if kind:
            qs = qs.filter(kind=kind)
        return qs

    @staticmethod
    def _asset_url(asset: AdopterVerificationAsset) -> str:
        base = getattr(settings, "WOOFER_PUBLIC_API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
        return f"{base}{asset.file.url}"

    @staticmethod
    def _serialize_asset(asset: AdopterVerificationAsset) -> dict:
        return {
            "asset_id": str(asset.asset_id),
            "kind": asset.kind,
            "original_name": asset.original_name,
            "content_type": asset.content_type,
            "uploaded_at": asset.uploaded_at,
            "url": UserVerificationService._asset_url(asset),
        }

    @staticmethod
    def build_asset_summary(profile: AdopterProfile) -> dict:
        assets = list(UserVerificationService._asset_queryset(profile))
        id_document = next(
            (asset for asset in assets if asset.kind == AdopterVerificationAsset.Kind.ID_DOCUMENT),
            None,
        )
        residence_proof = next(
            (asset for asset in assets if asset.kind == AdopterVerificationAsset.Kind.RESIDENCE_PROOF),
            None,
        )
        home_photos = [
            asset for asset in assets if asset.kind == AdopterVerificationAsset.Kind.HOME_PHOTO
        ][:6]

        return {
            "id_document": (
                UserVerificationService._serialize_asset(id_document)
                if id_document
                else None
            ),
            "residence_proof": (
                UserVerificationService._serialize_asset(residence_proof)
                if residence_proof
                else None
            ),
            "home_photos": [
                UserVerificationService._serialize_asset(asset)
                for asset in home_photos
            ],
            "counts": {
                "id_document": 1 if id_document else 0,
                "residence_proof": 1 if residence_proof else 0,
                "home_photos": len(home_photos),
            },
        }

    @staticmethod
    def upload_asset(user, *, kind: str, uploaded_file):
        if not uploaded_file:
            raise serializers.ValidationError({"file": "Choose a file to upload first."})

        profile = UserProfileService.get_or_create_profile(user)
        kind_value = str(kind or "").strip().upper()
        valid_kinds = {choice for choice, _label in AdopterVerificationAsset.Kind.choices}
        if kind_value not in valid_kinds:
            raise serializers.ValidationError({"kind": "Unknown verification asset type."})

        size = getattr(uploaded_file, "size", 0) or 0
        if size > UserVerificationService.MAX_UPLOAD_BYTES:
            raise serializers.ValidationError(
                {"file": "Keep uploads under 10 MB so shelters receive something lightweight and reviewable."}
            )

        content_type = str(getattr(uploaded_file, "content_type", "") or "").lower()
        if kind_value == AdopterVerificationAsset.Kind.HOME_PHOTO and not content_type.startswith("image/"):
            raise serializers.ValidationError({"file": "Home photos need to be image files."})

        if kind_value in UserVerificationService.SINGLE_ASSET_KINDS:
            for existing in UserVerificationService._asset_queryset(profile, kind=kind_value):
                existing.file.delete(save=False)
                existing.delete()

        asset = AdopterVerificationAsset.objects.create(
            profile=profile,
            kind=kind_value,
            file=uploaded_file,
            original_name=getattr(uploaded_file, "name", "") or "",
            content_type=getattr(uploaded_file, "content_type", "") or "",
        )
        return asset

    @staticmethod
    def delete_asset(user, *, asset_id):
        profile = UserProfileService.get_or_create_profile(user)
        try:
            asset = AdopterVerificationAsset.objects.get(profile=profile, asset_id=asset_id)
        except AdopterVerificationAsset.DoesNotExist as exc:
            raise serializers.ValidationError({"asset": "That verification file could not be found."}) from exc

        asset_kind = asset.kind
        asset.file.delete(save=False)
        asset.delete()

        update_fields = {"updated_at"}
        if asset_kind == AdopterVerificationAsset.Kind.ID_DOCUMENT:
            profile.id_verification_status = AdopterProfile.VerificationStatus.NOT_STARTED
            update_fields.add("id_verification_status")
        if asset_kind in {
            AdopterVerificationAsset.Kind.RESIDENCE_PROOF,
            AdopterVerificationAsset.Kind.HOME_PHOTO,
        }:
            profile.housing_verification_status = AdopterProfile.VerificationStatus.NOT_STARTED
            update_fields.add("housing_verification_status")

        profile.save(update_fields=sorted(update_fields))
        return profile

    @staticmethod
    def _identity_ready(user, profile: AdopterProfile, asset_summary: dict | None = None) -> bool:
        required_values = [
            user.first_name,
            user.last_name,
            user.email,
        ]
        return all(required_values)

    @staticmethod
    def _full_ready(user, profile: AdopterProfile, asset_summary: dict | None = None) -> bool:
        summary = asset_summary or UserVerificationService.build_asset_summary(profile)
        return (
            UserVerificationService._profile_readiness(user, profile)
            and bool(summary["counts"]["residence_proof"])
            and summary["counts"]["home_photos"] > 0
        )

    @staticmethod
    def submit_identity_verification(user) -> AdopterProfile:
        profile = UserProfileService.get_or_create_profile(user)
        asset_summary = UserVerificationService.build_asset_summary(profile)
        if not UserVerificationService._identity_ready(user, profile, asset_summary):
            raise serializers.ValidationError(
                {
                    "verification": (
                        "Add your full name, email, phone number, and an ID upload before submitting identity verification."
                    )
                }
            )

        if profile.id_verification_status != AdopterProfile.VerificationStatus.VERIFIED:
            profile.id_verification_status = AdopterProfile.VerificationStatus.IN_REVIEW
            profile.save(update_fields=["id_verification_status", "updated_at"])
        return profile

    @staticmethod
    def submit_full_verification(user) -> AdopterProfile:
        profile = UserProfileService.get_or_create_profile(user)
        asset_summary = UserVerificationService.build_asset_summary(profile)
        if profile.verification_payment_status != AdopterProfile.VerificationPaymentStatus.PAID:
            raise serializers.ValidationError(
                {
                    "verification": (
                        "Unlock Woofer Verified before sending Stripe Identity for the stronger trust badge."
                    )
                }
            )
        if not UserVerificationService._full_ready(user, profile, asset_summary):
            raise serializers.ValidationError(
                {
                    "verification": (
                        "Finish your contact details, add proof of residence, and upload at least one home photo before sending a stronger rescue packet."
                    )
                }
            )

        profile.housing_verification_status = AdopterProfile.VerificationStatus.IN_REVIEW
        profile.save(update_fields=["housing_verification_status", "updated_at"])
        return profile

    @staticmethod
    def can_apply(user, profile: AdopterProfile | None = None) -> bool:
        profile = profile or UserProfileService.get_or_create_profile(user)
        asset_summary = UserVerificationService.build_asset_summary(profile)
        return UserVerificationService._full_ready(user, profile, asset_summary)

    @staticmethod
    def assert_can_apply(user) -> AdopterProfile:
        profile = UserProfileService.get_or_create_profile(user)
        if not UserVerificationService.can_apply(user, profile):
            raise serializers.ValidationError(
                {
                    "verification": (
                        "Finish your contact details, add proof of residence, and upload at least one home photo before sending applications through Woofer."
                    )
                }
            )
        return profile

    @staticmethod
    def build_profile_verification(user, profile: AdopterProfile | None = None) -> dict:
        profile = profile or UserProfileService.get_or_create_profile(user)
        asset_summary = UserVerificationService.build_asset_summary(profile)
        application_ready = UserVerificationService._full_ready(user, profile, asset_summary)
        application_quota = ApplicationLimitService.build_summary(user, profile)
        return {
            "can_apply": application_ready and application_quota["remaining"] > 0,
            "application_ready": application_ready,
            "application_quota": application_quota,
            "id_ready": UserVerificationService._identity_ready(user, profile, asset_summary),
            "full_ready": application_ready,
            "woofer_verified": (
                profile.id_verification_status == AdopterProfile.VerificationStatus.VERIFIED
            ),
            "id_verification_status": profile.id_verification_status,
            "id_verification_provider": profile.id_verification_provider,
            "id_verification_verified_at": profile.id_verification_verified_at,
            "id_verification_last_checked_at": profile.id_verification_last_checked_at,
            "id_verification_last_error": profile.id_verification_last_error,
            "housing_verification_status": profile.housing_verification_status,
            "verification_payment_status": profile.verification_payment_status,
            "assets": asset_summary,
        }

    @staticmethod
    def build_handoff_verification(user, profile: AdopterProfile | None = None) -> dict:
        verification = UserVerificationService.build_profile_verification(user, profile)
        asset_summary = verification["assets"]
        return {
            "can_apply": verification["can_apply"],
            "application_ready": verification["full_ready"],
            "application_quota": verification["application_quota"],
            "woofer_verified": verification["woofer_verified"],
            "id_verification_status": verification["id_verification_status"],
            "id_verification_provider": verification["id_verification_provider"],
            "id_verification_verified_at": verification["id_verification_verified_at"],
            "rescue_ready_packet_status": verification["housing_verification_status"],
            "verification_payment_status": verification["verification_payment_status"],
            "documents": {
                "proof_of_residence_uploaded": bool(asset_summary["counts"]["residence_proof"]),
                "home_photo_count": asset_summary["counts"]["home_photos"],
            },
            "artifacts": {
                "proof_of_residence_url": (
                    asset_summary["residence_proof"]["url"]
                    if asset_summary["residence_proof"]
                    else ""
                ),
                "home_photo_urls": [
                    asset["url"] for asset in asset_summary["home_photos"]
                ],
            },
        }
