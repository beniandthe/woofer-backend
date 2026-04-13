from dataclasses import dataclass
from time import perf_counter
from typing import Optional, Tuple, List
import math
from decimal import Decimal
from django.conf import settings
from adoption.models import Pet, AdopterProfile, Interest, PetSeen, Application
from adoption.profile_preferences import normalize_profile_preferences
from adoption.services.ranking_service import RankedPet, RankingService, DIVERSITY_TARGET_BOOSTED_RATIO, DIVERSITY_MIN_NORMAL_PER_PAGE
from adoption.services.ranked_cursor import decode_rank_cursor, encode_rank_cursor
from django.db.models import Count, Subquery
from adoption.services.user_profile_service import UserProfileService
from adoption.services.zip_geo_service import ZipGeoService

DEFAULT_LIMIT = 20
MAX_LIMIT = 50
MAX_CANDIDATES = 500  # MVP
FEED_MODE_BEST_MATCH = "best_match"
FEED_MODE_NEWEST = "newest"
FEED_MODE_OVERLOOKED = "overlooked"
FEED_MODE_NEARBY = "nearby"
VALID_FEED_MODES = [
    FEED_MODE_BEST_MATCH,
    FEED_MODE_NEWEST,
    FEED_MODE_OVERLOOKED,
    FEED_MODE_NEARBY,
]


@dataclass
class FeedExecutionStats:
    profile_ms: float = 0.0
    candidate_query_ms: float = 0.0
    precise_distance_ms: float = 0.0
    ranking_ms: float = 0.0
    diversity_ms: float = 0.0
    cursor_ms: float = 0.0
    page_selection_ms: float = 0.0
    candidate_count: int = 0
    post_distance_count: int = 0
    ranked_count: int = 0
    page_count: int = 0
    distance_filter_applied: bool = False
    candidate_cap: int = 0


class PetFeedService:
    @staticmethod
    def get_feed(user, cursor: Optional[str], limit: Optional[int], mode: Optional[str] = None) -> Tuple[List[Pet], Optional[str]]:
        pets, next_cursor, _ = PetFeedService._get_feed_internal(user, cursor, limit, include_stats=False, mode=mode)
        return pets, next_cursor

    @staticmethod
    def get_feed_debug(
        user,
        cursor: Optional[str],
        limit: Optional[int],
        mode: Optional[str] = None,
    ) -> Tuple[List[Pet], Optional[str], FeedExecutionStats]:
        pets, next_cursor, stats = PetFeedService._get_feed_internal(user, cursor, limit, include_stats=True, mode=mode)
        return pets, next_cursor, stats

    @staticmethod
    def _get_feed_internal(
        user,
        cursor: Optional[str],
        limit: Optional[int],
        include_stats: bool,
        mode: Optional[str],
    ) -> Tuple[List[Pet], Optional[str], Optional[FeedExecutionStats]]:
        mode = PetFeedService.normalize_mode(mode)
        lim = limit or DEFAULT_LIMIT
        lim = min(max(lim, 1), MAX_LIMIT)
        candidate_cap = PetFeedService._candidate_cap(lim)
        stats = FeedExecutionStats() if include_stats else None
        if stats is not None:
            stats.candidate_cap = candidate_cap

        started = perf_counter()
        profile = UserProfileService.get_or_create_profile(user)
        if stats is not None:
            stats.profile_ms = (perf_counter() - started) * 1000.0
        home_center = PetFeedService._resolve_home_center(profile)

        base_qs = (
            Pet.objects
            .active_for_feed()
        )
        if mode == FEED_MODE_NEARBY and home_center is not None:
            base_qs = base_qs.exclude(organization__latitude__isnull=True).exclude(organization__longitude__isnull=True)

        # APPLY PROFILE FILTERS (returns distance_ctx)
        base_qs, distance_ctx = PetFeedService._apply_profile_filters(base_qs, profile, home_center=home_center)

        # Exclude "already decided" pets (user scoped)
        if user is not None and getattr(user, "is_authenticated", False):
            liked_pet_ids = Interest.objects.filter(user=user).values("pet_id")
            applied_pet_ids = Application.objects.filter(user=user).values("pet_id")
            passed_pet_ids = PetSeen.objects.filter(user=user).values("pet_id")

            base_qs = (
                base_qs
                .exclude(pet_id__in=Subquery(liked_pet_ids))
                .exclude(pet_id__in=Subquery(applied_pet_ids))
                .exclude(pet_id__in=Subquery(passed_pet_ids))
            )

        # Candidate set: stable deterministic DB fetch
        started = perf_counter()
        candidates = list(
            base_qs
            .order_by("-listed_at", "-pet_id")[:candidate_cap]
        )
        if stats is not None:
            stats.candidate_query_ms = (perf_counter() - started) * 1000.0
            stats.candidate_count = len(candidates)

        # PRECISE DISTANCE FILTER (after DB filter/candidate cap)
        if distance_ctx is not None:
            started = perf_counter()
            center_lat, center_lon = distance_ctx["center"]
            max_miles = distance_ctx["miles"]

            candidates = [
                p for p in candidates
                if PetFeedService._within_radius_miles(
                    center_lat, center_lon,
                    getattr(p.organization, "latitude", None),
                    getattr(p.organization, "longitude", None),
                    max_miles,
                )
            ]
            if stats is not None:
                stats.precise_distance_ms = (perf_counter() - started) * 1000.0
                stats.distance_filter_applied = True

        if stats is not None and not stats.distance_filter_applied:
            stats.post_distance_count = len(candidates)

        PetFeedService._attach_pass_feedback(candidates)

        started = perf_counter()
        ranked = PetFeedService._rank_candidates_for_mode(
            candidates,
            profile=profile,
            mode=mode,
            home_center=home_center,
        )
        if stats is not None:
            stats.ranking_ms = (perf_counter() - started) * 1000.0
            stats.post_distance_count = len(candidates)
            stats.ranked_count = len(ranked)

        if mode == FEED_MODE_BEST_MATCH:
            started = perf_counter()
            ranked = PetFeedService._apply_diversity_slotting(ranked)
            if stats is not None:
                stats.diversity_ms = (perf_counter() - started) * 1000.0

        if cursor:
            started = perf_counter()
            last_score, last_pet_id = decode_rank_cursor(cursor)
            ranked = [
                rp for rp in ranked
                if (rp.score < last_score) or (rp.score == last_score and str(rp.pet.pet_id) < last_pet_id)
            ]
            if stats is not None:
                stats.cursor_ms = (perf_counter() - started) * 1000.0

        started = perf_counter()
        if mode == FEED_MODE_BEST_MATCH:
            page = PetFeedService._select_page_with_diversity(ranked, lim)
        else:
            page = ranked[:lim]
        pets = [rp.pet for rp in page]
        if stats is not None:
            stats.page_selection_ms = (perf_counter() - started) * 1000.0
            stats.page_count = len(page)

        if len(page) < lim:
            return pets, None, stats

        last = page[-1]
        next_cursor = encode_rank_cursor(last.score, str(last.pet.pet_id))
        return pets, next_cursor, stats

    @staticmethod
    def _candidate_cap(limit: int) -> int:
        configured = int(getattr(settings, "WOOFER_FEED_MAX_CANDIDATES", MAX_CANDIDATES))
        configured = max(limit, configured)
        return min(configured, 5000)

    @staticmethod
    def normalize_mode(mode: Optional[str]) -> str:
        candidate = (mode or FEED_MODE_BEST_MATCH).strip().lower()
        if candidate not in VALID_FEED_MODES:
            return FEED_MODE_BEST_MATCH
        return candidate

    @staticmethod
    def is_valid_mode(mode: Optional[str]) -> bool:
        if mode is None:
            return True
        return mode.strip().lower() in VALID_FEED_MODES

    @staticmethod
    def _rank_candidates_for_mode(candidates, profile: AdopterProfile, mode: str, home_center):
        ranked = RankingService.rank(candidates, profile=profile)

        if mode == FEED_MODE_NEWEST:
            return PetFeedService._remap_ranked_scores(
                ranked,
                scorer=lambda rp: RankingService._recency_score(rp.pet.listed_at),
            )

        if mode == FEED_MODE_OVERLOOKED:
            boosted = [rp for rp in ranked if RankingService.is_boosted(rp.reasons)]
            return boosted or ranked

        if mode == FEED_MODE_NEARBY and home_center is not None:
            center_lat, center_lon = home_center
            return PetFeedService._remap_ranked_scores(
                ranked,
                scorer=lambda rp: PetFeedService._distance_mode_score(
                    center_lat,
                    center_lon,
                    getattr(rp.pet.organization, "latitude", None),
                    getattr(rp.pet.organization, "longitude", None),
                ),
            )

        return ranked

    @staticmethod
    def _attach_pass_feedback(candidates):
        pet_ids = [pet.pet_id for pet in candidates]
        if not pet_ids:
            return

        feedback_rows = (
            PetSeen.objects
            .filter(pet_id__in=pet_ids)
            .exclude(reason_code="")
            .values("pet_id", "reason_code")
            .annotate(count=Count("pet_id"))
        )

        feedback_by_pet = {}
        for row in feedback_rows:
            pet_id = str(row["pet_id"])
            feedback_by_pet.setdefault(pet_id, {})[row["reason_code"]] = int(row["count"])

        for pet in candidates:
            setattr(pet, "_woofer_pass_feedback", feedback_by_pet.get(str(pet.pet_id), {}))

    @staticmethod
    def _remap_ranked_scores(ranked, scorer):
        remapped = []
        for rp in ranked:
            score = scorer(rp)
            if score is None:
                continue
            remapped.append(RankedPet(pet=rp.pet, score=score, reasons=rp.reasons))

        remapped.sort(key=lambda rp: (rp.score, str(rp.pet.pet_id)), reverse=True)
        return remapped

    @staticmethod
    def _apply_diversity_slotting(ranked):
        """
        Deterministically mix boosted and non-boosted pets.
        Keeps ordering stable within each group.
        Guarantees termination.
        """
        boosted = []
        normal = []

        for rp in ranked:
            if RankingService.is_boosted(rp.reasons):
                boosted.append(rp)
            else:
                normal.append(rp)

        if not boosted or not normal:
            return ranked

        total = len(ranked)

        # target boosted count within the first total items
        target_boosted = int(total * DIVERSITY_TARGET_BOOSTED_RATIO)
        target_boosted = max(1, min(target_boosted, len(boosted)))

        mixed = []
        b_i = 0
        n_i = 0
        boosted_used = 0

        # Hard guarantee: at most 'total' appends
        while len(mixed) < total:
            # Prefer boosted until we hit the target, BUT if normal is exhausted,
            # we must keep consuming boosted so we terminate
            if b_i < len(boosted) and (boosted_used < target_boosted or n_i >= len(normal)):
                mixed.append(boosted[b_i])
                b_i += 1
                boosted_used += 1
                continue

            if n_i < len(normal):
                mixed.append(normal[n_i])
                n_i += 1
                continue

            # If we get here, normal is exhausted, consume remaining boosted
            if b_i < len(boosted):
                mixed.append(boosted[b_i])
                b_i += 1
                continue

            # Nothing left 
            break

        return mixed

    @staticmethod
    def _apply_profile_filters(qs, profile: AdopterProfile, home_center=None):
        """
        Returns: (qs, distance_ctx)
        distance_ctx is either None or {"center": (lat, lon), "miles": md}

        12.5.4 rule:
        If home_postal_code and max_distance_miles are present and valid:
          - require org lat/lon (exclude missing)
          - filter via haversine in python (after candidate fetch)
        """
        prefs = normalize_profile_preferences(profile.preferences or {})

        preferred_species = prefs.get("preferred_species") or []
        if preferred_species:
            qs = qs.filter(species__in=preferred_species)

        preferred_sizes = prefs.get("preferred_sizes") or []
        if preferred_sizes:
            qs = qs.filter(size__in=preferred_sizes)

        preferred_age_groups = prefs.get("preferred_age_groups") or []
        if preferred_age_groups:
            qs = qs.filter(age_group__in=preferred_age_groups)

        distance_ctx = None

        home_zip_raw = (profile.home_postal_code or "").strip()
        home_zip = ZipGeoService.normalize_zip(home_zip_raw)
        max_distance = (prefs or {}).get("max_distance_miles")

        md: Optional[int] = None
        if max_distance is not None:
            try:
                md = int(max_distance)
            except (TypeError, ValueError):
                md = None

        if home_zip and md is not None and md > 0:
            latlon = home_center

            if latlon is not None:
                center_lat, center_lon = latlon
                distance_ctx = {"center": (center_lat, center_lon), "miles": md}

                # Exclude orgs that cannot be distance filtered
                qs = qs.exclude(organization__latitude__isnull=True).exclude(organization__longitude__isnull=True)

                # Optional: DB-side bounding box to reduce candidates BEFORE Python haversine
                lat_delta, lon_delta = PetFeedService._bbox_deltas_miles(center_lat, md)
                lat_min = Decimal(str(center_lat - lat_delta))
                lat_max = Decimal(str(center_lat + lat_delta))
                lon_min = Decimal(str(center_lon - lon_delta))
                lon_max = Decimal(str(center_lon + lon_delta))

                qs = qs.filter(
                    organization__latitude__gte=lat_min,
                    organization__latitude__lte=lat_max,
                    organization__longitude__gte=lon_min,
                    organization__longitude__lte=lon_max,
                )

        # Lean MVP hard constraints
        hard_constraints = prefs.get("hard_constraints") or []
        for c in hard_constraints:
            if isinstance(c, str) and c.strip():
                qs = qs.filter(temperament_tags__contains=[c.strip()])

        return qs, distance_ctx

    @staticmethod
    def _resolve_home_center(profile: AdopterProfile):
        home_zip_raw = (profile.home_postal_code or "").strip()
        home_zip = ZipGeoService.normalize_zip(home_zip_raw)
        if not home_zip:
            return None

        home = ZipGeoService.lookup(home_zip)
        return PetFeedService._extract_lat_lon(home)

    @staticmethod
    def _select_page_with_diversity(ranked, lim: int):
        """
        Cursor-safe diversity:
        - ranked is already globally sorted (score desc, pet_id desc)
        - we SELECT a page without reordering the list
        - enforce boosted cap + at least some normal when available
        """
        if lim <= 0:
            return []

        # Pre-scan counts to decide if we can enforce normal presence
        boosted_total = 0
        normal_total = 0
        for rp in ranked:
            if RankingService.is_boosted(rp.reasons):
                boosted_total += 1
            else:
                normal_total += 1

        # If only one type exists, just take the first page
        if boosted_total == 0 or normal_total == 0:
            return ranked[:lim]

        # Max boosted allowed in the page
        max_boosted = int(math.ceil(lim * DIVERSITY_TARGET_BOOSTED_RATIO))
        max_boosted = max(1, min(max_boosted, boosted_total))

        # Enforce at least one normal if possible
        min_normal = min(DIVERSITY_MIN_NORMAL_PER_PAGE, normal_total)
        # Therefore max boosted can't consume the whole page
        max_boosted = min(max_boosted, lim - min_normal)

        selected = []
        boosted_used = 0
        normal_used = 0

        # First pass fill respecting max_boosted
        for rp in ranked:
            if len(selected) >= lim:
                break

            is_boosted = RankingService.is_boosted(rp.reasons)

            if is_boosted:
                if boosted_used >= max_boosted:
                    continue
                boosted_used += 1
                selected.append(rp)
            else:
                normal_used += 1
                selected.append(rp)

        # If we didn't fill the page because we skipped too many boosted,
        # fill remaining slots with whatever is next in ranked order
        if len(selected) < lim:
            chosen_ids = {str(rp.pet.pet_id) for rp in selected}
            for rp in ranked:
                if len(selected) >= lim:
                    break
                if str(rp.pet.pet_id) in chosen_ids:
                    continue
                selected.append(rp)

        return selected

    @staticmethod
    def _extract_lat_lon(obj):
        """
        ZipGeoService.lookup() may return a dict, tuple, or object.
        Normalize to (float_lat, float_lon) or None.
        """
        if obj is None:
            return None

        lat = lon = None
        if isinstance(obj, dict):
            lat = obj.get("lat") or obj.get("latitude")
            lon = obj.get("lon") or obj.get("longitude")
        elif isinstance(obj, (tuple, list)) and len(obj) >= 2:
            lat, lon = obj[0], obj[1]
        else:
            lat = getattr(obj, "lat", None) or getattr(obj, "latitude", None)
            lon = getattr(obj, "lon", None) or getattr(obj, "longitude", None)

        if lat is None or lon is None:
            return None

        try:
            return float(lat), float(lon)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _bbox_deltas_miles(center_lat: float, miles: int):
        """
        Approx degrees per mile bounding box.
        """
        # 1 deg lat ~ 69 miles
        lat_delta = float(miles) / 69.0
        # 1 deg lon ~ 69*cos(lat) miles
        denom = 69.0 * max(0.1, math.cos(math.radians(center_lat)))
        lon_delta = float(miles) / denom
        return lat_delta, lon_delta

    @staticmethod
    def _distance_miles(center_lat, center_lon, org_lat, org_lon):
        if org_lat is None or org_lon is None:
            return None

        try:
            lat2 = float(org_lat)
            lon2 = float(org_lon)
        except (TypeError, ValueError):
            return None

        r_miles = 3958.7613
        dlat = math.radians(lat2 - center_lat)
        dlon = math.radians(lon2 - center_lon)

        a = (
            math.sin(dlat / 2) ** 2
            + math.cos(math.radians(center_lat)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
        )
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        return r_miles * c

    @staticmethod
    def _distance_mode_score(center_lat, center_lon, org_lat, org_lon):
        distance = PetFeedService._distance_miles(center_lat, center_lon, org_lat, org_lon)
        if distance is None:
            return None
        return -distance

    @staticmethod
    def _within_radius_miles(center_lat, center_lon, org_lat, org_lon, max_miles: int) -> bool:
        distance = PetFeedService._distance_miles(center_lat, center_lon, org_lat, org_lon)
        if distance is None:
            return False
        return distance <= float(max_miles)
