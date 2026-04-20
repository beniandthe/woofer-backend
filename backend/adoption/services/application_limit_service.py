from __future__ import annotations

from datetime import timedelta

from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import serializers

from adoption.models import AdopterProfile, Application


class ApplicationLimitService:
    WINDOW_DAYS = 30
    FREE_TIER_LIMIT = 3
    VERIFIED_TIER_LIMIT = 10

    @classmethod
    def _tier_code(cls, profile: AdopterProfile) -> str:
        if profile.id_verification_status == AdopterProfile.VerificationStatus.VERIFIED:
            return "woofer_verified"
        return "application_ready"

    @classmethod
    def _tier_label(cls, profile: AdopterProfile) -> str:
        if cls._tier_code(profile) == "woofer_verified":
            return "Woofer Verified"
        return "Application-ready"

    @classmethod
    def _tier_limit(cls, profile: AdopterProfile) -> int:
        if cls._tier_code(profile) == "woofer_verified":
            return cls.VERIFIED_TIER_LIMIT
        return cls.FREE_TIER_LIMIT

    @classmethod
    def _window_start(cls, now):
        return now - timedelta(days=cls.WINDOW_DAYS)

    @classmethod
    def build_summary(cls, user, profile: AdopterProfile, *, now=None) -> dict:
        now = now or timezone.now()
        window_start = cls._window_start(now)
        limit = cls._tier_limit(profile)
        tier_code = cls._tier_code(profile)

        in_window = (
            Application.objects.filter(user=user, created_at__gte=window_start)
            .order_by("created_at")
        )
        used = in_window.count()
        remaining = max(limit - used, 0)

        next_reset_at = None
        oldest_application = in_window.first()
        if oldest_application is not None:
            next_reset_at = oldest_application.created_at + timedelta(days=cls.WINDOW_DAYS)
            next_reset_at = next_reset_at.isoformat().replace("+00:00", "Z")

        return {
            "tier_code": tier_code,
            "tier_label": cls._tier_label(profile),
            "limit": limit,
            "used": used,
            "remaining": remaining,
            "window_days": cls.WINDOW_DAYS,
            "is_verified_tier": tier_code == "woofer_verified",
            "next_reset_at": next_reset_at,
        }

    @classmethod
    def can_submit_new_application(cls, user, profile: AdopterProfile, *, now=None) -> bool:
        summary = cls.build_summary(user, profile, now=now)
        return summary["remaining"] > 0

    @classmethod
    def assert_can_submit_new_application(cls, user, profile: AdopterProfile, *, now=None) -> dict:
        summary = cls.build_summary(user, profile, now=now)
        if summary["remaining"] > 0:
            return summary

        reset_date = ""
        if summary["next_reset_at"] is not None:
            parsed = parse_datetime(summary["next_reset_at"])
            if parsed is not None:
                if timezone.is_naive(parsed):
                    parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
                localized = timezone.localtime(parsed)
                reset_date = localized.strftime("%b %d, %Y")

        if summary["tier_code"] == "woofer_verified":
            message = (
                f"You've reached your Woofer Verified application limit of "
                f"{summary['limit']} in the current {summary['window_days']}-day window."
            )
            if reset_date:
                message += f" Another slot opens on {reset_date}."
        else:
            message = (
                f"You've reached your free Woofer application limit of "
                f"{summary['limit']} in the current {summary['window_days']}-day window."
            )
            if reset_date:
                message += f" Another slot opens on {reset_date}."
            message += " Woofer Verified raises that limit and adds a stronger trust badge."

        raise serializers.ValidationError({"applications": message})
