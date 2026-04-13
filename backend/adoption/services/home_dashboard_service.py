from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional

from django.utils import timezone

from adoption.models import Interest, Pet
from adoption.services.application_journey_service import ApplicationJourneyService
from adoption.services.application_service import ApplicationService
from adoption.services.pet_feed_service import PetFeedService
from adoption.services.user_profile_service import UserProfileService


@dataclass
class HomeDashboardResult:
    previous_visit_at: Optional[datetime]
    current_visit_at: datetime
    new_match_count: int
    new_matches: List[Pet]
    shortlist_count: int
    shortlist_preview: list
    application_summary: dict
    alerts: list[dict]


class HomeDashboardService:
    @staticmethod
    def build(user) -> HomeDashboardResult:
        profile = UserProfileService.get_or_create_profile(user)
        previous_visit_at = profile.last_home_visit_at
        current_visit_at = timezone.now()

        newest_candidates, _ = PetFeedService.get_feed(user, cursor=None, limit=12, mode="newest")
        new_matches = []
        if previous_visit_at is not None:
            new_matches = [
                pet for pet in newest_candidates
                if pet.listed_at and pet.listed_at > previous_visit_at
            ][:4]

        shortlist_items = list(Interest.objects.for_user_list(user)[:3])
        shortlist_preview = [
            {
                "pet_id": str(item.pet.pet_id),
                "name": item.pet.name,
                "organization_name": item.pet.organization.name,
                "organization_location": item.pet.organization.location,
            }
            for item in shortlist_items
        ]
        shortlist_count = Interest.objects.filter(user=user).count()

        applications = list(ApplicationService.list_applications(user))
        application_summary = {
            "total": len(applications),
            "action_required_count": 0,
            "waiting_count": 0,
            "follow_up_count": 0,
        }
        for app in applications:
            journey = ApplicationJourneyService.build(app)
            tone = journey.get("tone")
            if tone == "action_required":
                application_summary["action_required_count"] += 1
            elif tone == "follow_up":
                application_summary["follow_up_count"] += 1
            else:
                application_summary["waiting_count"] += 1

        alerts = []
        if application_summary["action_required_count"]:
            count = application_summary["action_required_count"]
            alerts.append(
                {
                    "kind": "application",
                    "title": f"{count} application{'s' if count != 1 else ''} need{'s' if count == 1 else ''} your next step",
                    "body": "Woofer is holding the thread so you can pick back up where rescues need something from you.",
                    "href": "/applications/",
                    "action_label": "Review applications",
                }
            )
        if previous_visit_at and new_matches:
            alerts.append(
                {
                    "kind": "new_matches",
                    "title": f"{len(new_matches)} new match{'es' if len(new_matches) != 1 else ''} since your last visit",
                    "body": "Fresh arrivals that fit your feed are waiting near the top of the newest lane.",
                    "href": "/?mode=newest",
                    "action_label": "See new matches",
                }
            )
        if shortlist_count:
            alerts.append(
                {
                    "kind": "likes",
                    "title": f"You still have {shortlist_count} pet{'s' if shortlist_count != 1 else ''} in your likes",
                    "body": "Come back to the pets you liked whenever you want to compare, apply, or narrow things down.",
                    "href": "/likes/",
                    "action_label": "Open likes",
                }
            )

        profile.last_home_visit_at = current_visit_at
        profile.save(update_fields=["last_home_visit_at", "updated_at"])

        return HomeDashboardResult(
            previous_visit_at=previous_visit_at,
            current_visit_at=current_visit_at,
            new_match_count=len(new_matches),
            new_matches=new_matches,
            shortlist_count=shortlist_count,
            shortlist_preview=shortlist_preview,
            application_summary=application_summary,
            alerts=alerts,
        )
