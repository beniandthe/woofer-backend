from time import perf_counter

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.conf import settings
from django.db import connection, reset_queries, transaction
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from adoption.api.serializers.applications_list import ApplicationsListItemSerializer
from adoption.api.serializers.interests_list import InterestsListItemSerializer
from adoption.api.serializers.pets_detail import PetDetailSerializer
from adoption.api.serializers.pets_feed import PetFeedItemSerializer
from adoption.api.serializers.profile import AdopterProfileSerializer
from adoption.models import AdopterProfile, Application, Interest, Organization, Pet, RiskClassification
from adoption.services.application_service import ApplicationService
from adoption.services.interest_service import InterestService
from adoption.services.pet_feed_service import PetFeedService
from adoption.services.pet_service import PetService
from adoption.services.user_profile_service import UserProfileService


class Command(BaseCommand):
    help = "Profile the DB-backed query paths used by the current Woofer web experience."

    def add_arguments(self, parser):
        parser.add_argument("--username", type=str, default="db_profile_user")
        parser.add_argument("--feed-limit", type=int, default=20)
        parser.add_argument("--seed-pets", type=int, default=0)
        parser.add_argument("--seed-orgs", type=int, default=12)
        parser.add_argument("--include-sql", action="store_true")
        parser.add_argument("--sample-sql", type=int, default=2)
        parser.add_argument("--candidate-cap", type=int)
        parser.add_argument(
            "--persist-seed",
            action="store_true",
            help="Persist benchmark seed data instead of rolling it back after profiling.",
        )

    def handle(self, *args, **options):
        seed_pets = max(0, int(options["seed_pets"]))
        seed_orgs = max(1, int(options["seed_orgs"]))
        persist_seed = bool(options["persist_seed"])
        should_rollback_seed = seed_pets > 0 and not persist_seed

        if should_rollback_seed:
            with transaction.atomic():
                result = self._run_profile(options, seed_pets=seed_pets, seed_orgs=seed_orgs)
                transaction.set_rollback(True)
        else:
            result = self._run_profile(options, seed_pets=seed_pets, seed_orgs=seed_orgs)

        user = result["user"]
        feed_limit = result["feed_limit"]
        report = result["report"]
        feed_stats = result["feed_stats"]
        candidate_cap_override = result["candidate_cap_override"]
        sample_sql = max(0, int(options["sample_sql"]))
        include_sql = bool(options["include_sql"])

        self.stdout.write("")
        self.stdout.write(self.style.MIGRATE_HEADING("Woofer App Query Profile"))
        self.stdout.write(f"user={user.username} feed_limit={feed_limit} active_pets={Pet.objects.filter(status=Pet.Status.ACTIVE).count()}")
        self.stdout.write(f"interests={Interest.objects.filter(user=user).count()} applications={Application.objects.filter(user=user).count()}")
        if candidate_cap_override is not None:
            self.stdout.write(f"candidate_cap_override={int(candidate_cap_override)}")

        for item in report:
            result = item["result"]
            summary = self._summarize_result(result)
            self.stdout.write(
                f"- {item['label']}: queries={item['queries']} time_ms={item['time_ms']:.2f} {summary}".rstrip()
            )
            if item["label"] == "feed_service":
                self.stdout.write(
                    "  feed_stages:"
                    f" profile_ms={feed_stats.profile_ms:.2f}"
                    f" candidate_query_ms={feed_stats.candidate_query_ms:.2f}"
                    f" precise_distance_ms={feed_stats.precise_distance_ms:.2f}"
                    f" ranking_ms={feed_stats.ranking_ms:.2f}"
                    f" diversity_ms={feed_stats.diversity_ms:.2f}"
                    f" cursor_ms={feed_stats.cursor_ms:.2f}"
                    f" page_selection_ms={feed_stats.page_selection_ms:.2f}"
                    f" candidate_cap={feed_stats.candidate_cap}"
                    f" candidate_count={feed_stats.candidate_count}"
                    f" post_distance_count={feed_stats.post_distance_count}"
                    f" page_count={feed_stats.page_count}"
                )

            if include_sql:
                for sql in item["sql"][:sample_sql]:
                    self.stdout.write(f"    SQL: {sql}")

        self.stdout.write("")
        if should_rollback_seed:
            self.stdout.write("Benchmark seed data was rolled back after profiling.")
        self.stdout.write(self.style.SUCCESS("Profile complete."))

    def _run_profile(self, options, *, seed_pets, seed_orgs):
        user = self._ensure_user(options["username"])
        profile = self._ensure_profile(user)

        if seed_pets:
            self._seed_benchmark_data(user=user, profile=profile, pet_count=seed_pets, org_count=seed_orgs)

        feed_limit = max(1, int(options["feed_limit"]))
        candidate_cap_override = options.get("candidate_cap")
        original_candidate_cap = getattr(settings, "WOOFER_FEED_MAX_CANDIDATES", None)
        if candidate_cap_override is not None:
            settings.WOOFER_FEED_MAX_CANDIDATES = int(candidate_cap_override)

        old_force_debug = connection.force_debug_cursor
        connection.force_debug_cursor = True
        try:
            report = [
                self._measure("profile_get", lambda: AdopterProfileSerializer(UserProfileService.get_or_create_profile(user)).data),
                self._measure("feed_service", lambda: PetFeedService.get_feed_debug(user, cursor=None, limit=feed_limit)),
            ]

            feed_items, next_cursor, feed_stats = report[-1]["result"]
            report.append(
                self._measure(
                    "feed_serialize",
                    lambda: PetFeedItemSerializer(
                        feed_items,
                        many=True,
                        context={"interest_map": {}},
                    ).data,
                )
            )

            if feed_items:
                report.append(
                    self._measure(
                        "pet_detail",
                        lambda: PetDetailSerializer(PetService.get_pet_detail(feed_items[0].pet_id)).data,
                    )
                )

            report.append(
                self._measure(
                    "interests_list",
                    lambda: InterestsListItemSerializer(
                        list(InterestService.list_interests(user)),
                        many=True,
                    ).data,
                )
            )
            report.append(
                self._measure(
                    "applications_list",
                    lambda: ApplicationsListItemSerializer(
                        list(ApplicationService.list_applications(user)),
                        many=True,
                    ).data,
                )
            )
        finally:
            connection.force_debug_cursor = old_force_debug
            if candidate_cap_override is not None:
                settings.WOOFER_FEED_MAX_CANDIDATES = original_candidate_cap

        return {
            "user": user,
            "feed_limit": feed_limit,
            "report": report,
            "feed_stats": feed_stats,
            "candidate_cap_override": candidate_cap_override,
        }

    def _measure(self, label, fn):
        reset_queries()
        with CaptureQueriesContext(connection) as captured:
            started = perf_counter()
            result = fn()
            elapsed_ms = (perf_counter() - started) * 1000.0

        return {
            "label": label,
            "queries": len(captured),
            "time_ms": elapsed_ms,
            "sql": [self._normalize_sql(q["sql"]) for q in captured.captured_queries],
            "result": result,
        }

    def _normalize_sql(self, sql):
        return " ".join((sql or "").split())

    def _summarize_result(self, result):
        if isinstance(result, tuple):
            if len(result) == 3:
                first, second, _ = result
            else:
                first, second = result
            if isinstance(first, list):
                return f"items={len(first)} next_cursor={'yes' if second else 'no'}"
            return f"tuple_items={len(result)}"
        if isinstance(result, list):
            return f"items={len(result)}"
        if isinstance(result, dict):
            return f"keys={len(result)}"
        if result is None:
            return "result=none"
        return f"type={type(result).__name__}"

    def _ensure_user(self, username):
        User = get_user_model()
        user, created = User.objects.get_or_create(
            username=username,
            defaults={"email": f"{username}@local.test"},
        )
        if created:
            user.set_password("pass1234")
            user.save(update_fields=["password"])
        return user

    def _ensure_profile(self, user):
        profile = UserProfileService.get_or_create_profile(user)
        profile.home_postal_code = "90012"
        profile.preferences = {
            "max_distance_miles": 75,
            "preferred_sizes": ["S", "M", "L"],
            "preferred_age_groups": ["BABY", "YOUNG", "ADULT", "SENIOR"],
            "open_to_foster": True,
        }
        profile.save(update_fields=["home_postal_code", "preferences"])
        return profile

    def _seed_benchmark_data(self, user, profile, pet_count, org_count):
        base_now = timezone.now()
        orgs = []

        for index in range(org_count):
            lat = 34.0537 + ((index % 4) * 0.18)
            lon = -118.2428 + ((index % 3) * 0.22)
            org, _ = Organization.objects.update_or_create(
                source="BENCH",
                source_org_id=f"bench-org-{index}",
                defaults={
                    "name": f"Benchmark Org {index}",
                    "contact_email": f"bench-org-{index}@example.com",
                    "location": f"Bench Zone {index % 6}",
                    "is_active": True,
                    "postal_code": "90012",
                    "latitude": lat,
                    "longitude": lon,
                    "geo_source": "BENCH",
                    "geo_updated_at": base_now,
                },
            )
            orgs.append(org)

        benchmark_pets = []
        for index in range(pet_count):
            org = orgs[index % len(orgs)]
            pet, _ = Pet.objects.update_or_create(
                source="BENCH",
                external_id=f"bench-pet-{index}",
                defaults={
                    "organization": org,
                    "name": f"Benchmark Pet {index}",
                    "species": Pet.Species.DOG if index % 5 else Pet.Species.CAT,
                    "status": Pet.Status.ACTIVE,
                    "listed_at": base_now - timezone.timedelta(hours=index),
                    "last_seen_at": base_now,
                    "age_group": ["BABY", "YOUNG", "ADULT", "SENIOR"][index % 4],
                    "size": ["S", "M", "L", "XL"][index % 4],
                    "sex": "FEMALE" if index % 2 else "MALE",
                    "breed_primary": "Mixed Breed",
                    "is_mixed": True,
                    "photos": [],
                    "raw_description": "Friendly benchmark pet with adaptable energy.",
                    "ai_description": "Friendly benchmark pet with adaptable energy.",
                    "temperament_tags": ["FRIENDLY"] if index % 2 == 0 else ["GOOD_WITH_CATS"],
                    "special_needs_flags": ["MEDICAL"] if index % 11 == 0 else [],
                    "apply_url": "https://example.org/apply" if index % 3 == 0 else "",
                    "apply_hint": "Use benchmark application flow",
                },
            )
            benchmark_pets.append(pet)

            RiskClassification.objects.update_or_create(
                pet=pet,
                defaults={
                    "is_long_stay": index % 7 == 0,
                    "is_senior": pet.age_group == "SENIOR",
                    "is_medical": index % 11 == 0,
                    "is_overlooked_breed_group": index % 5 == 0,
                    "recently_returned": index % 13 == 0,
                },
            )

        for pet in benchmark_pets[: min(12, len(benchmark_pets))]:
            Interest.objects.get_or_create(user=user, pet=pet)

        for pet in benchmark_pets[12 : min(20, len(benchmark_pets))]:
            Application.objects.update_or_create(
                user=user,
                pet=pet,
                defaults={
                    "organization": pet.organization,
                    "payload": {},
                    "profile_snapshot": {
                        "home_postal_code": profile.home_postal_code,
                        "preferences": profile.preferences,
                    },
                    "handoff_payload": {
                        "version": "v1",
                        "type": "APPLICATION_HANDOFF",
                        "generated_at": base_now.isoformat(),
                        "pet": {"apply_url": pet.apply_url},
                        "disclaimer": {"application_is_not_approval": True},
                    },
                },
            )
