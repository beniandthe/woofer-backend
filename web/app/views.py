from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from django.shortcuts import redirect, render

from .api_client import WooferAPIError, api_delete, api_get, api_post, api_put


WHY_SHOWN_COPY = {
    "LONG_STAY_BOOST": {
        "label": "Waiting longer",
        "blurb": "This pet has been listed for longer than most and deserves extra visibility.",
    },
    "SENIOR_BOOST": {
        "label": "Senior",
        "blurb": "Senior pets are often overlooked, so we help them get seen.",
    },
    "MEDICAL_BOOST": {
        "label": "Medical needs",
        "blurb": "Pets with medical needs can be harder to place, so we give them a boost.",
    },
    "OVERLOOKED_GROUP_BOOST": {
        "label": "Often overlooked",
        "blurb": "Some pets are historically under-selected, so we correct for that bias.",
    },
    "RECENTLY_RETURNED_BOOST": {
        "label": "Recently returned",
        "blurb": "This pet was returned and may need extra visibility to find a stable home.",
    },
    "PASS_FEEDBACK_VISIBILITY_BOOST": {
        "label": "Needs rerouting",
        "blurb": "Recent feedback suggests this pet may need to be shown more intentionally, not less often.",
    },
    "PASS_FEEDBACK_DISTANCE_MATCH": {
        "label": "Distance fit",
        "blurb": "This pet has often been passed for distance, and your location may make the fit more realistic.",
    },
    "PASS_FEEDBACK_HOME_MATCH": {
        "label": "Home fit",
        "blurb": "This pet has often been passed for home-size concerns, and your setup may fit better.",
    },
    "PASS_FEEDBACK_ACTIVITY_MATCH": {
        "label": "Energy fit",
        "blurb": "This pet has often been passed for energy or age, and your profile suggests a stronger match.",
    },
}

SPECIES_OPTIONS = [
    {"value": "DOG", "label": "Dogs"},
    {"value": "CAT", "label": "Cats"},
]

SIZE_OPTIONS = [
    {"value": "S", "label": "Small"},
    {"value": "M", "label": "Medium"},
    {"value": "L", "label": "Large"},
    {"value": "XL", "label": "Extra large"},
]

AGE_OPTIONS = [
    {"value": "BABY", "label": "Baby"},
    {"value": "YOUNG", "label": "Young"},
    {"value": "ADULT", "label": "Adult"},
    {"value": "SENIOR", "label": "Senior"},
]

FEED_MODES = [
    {
        "value": "best_match",
        "label": "Best Match",
        "blurb": "A balanced feed shaped by your profile and Woofer's fairness ranking.",
    },
    {
        "value": "newest",
        "label": "Newest",
        "blurb": "See the freshest arrivals first.",
    },
    {
        "value": "overlooked",
        "label": "Overlooked",
        "blurb": "Focus on pets who need extra visibility right now.",
    },
    {
        "value": "nearby",
        "label": "Nearby",
        "blurb": "Keep the search closer to home.",
    },
]

LISTING_REVIEW_STATE_OPTIONS = [
    {"value": "", "label": "All review states"},
    {"value": "HELD", "label": "Held"},
    {"value": "ALT_USAGE", "label": "Alternate usage"},
    {"value": "PUBLISHED", "label": "Published"},
]

LISTING_REVIEW_KIND_OPTIONS = [
    {"value": "", "label": "All listing kinds"},
    {"value": "INCOMPLETE", "label": "Incomplete"},
    {"value": "FOSTER_APPEAL", "label": "Foster appeal"},
    {"value": "ORG_PROMO", "label": "Org promo"},
    {"value": "ADOPTABLE_PET", "label": "Adoptable pet"},
]

ENRICHMENT_REVIEW_ASSET_OPTIONS = [
    {"value": "", "label": "All enrichment"},
    {"value": "TEXT", "label": "Text"},
    {"value": "PHOTO", "label": "Photo"},
]

ENRICHMENT_REVIEW_STATUS_OPTIONS = [
    {"value": "", "label": "All review states"},
    {"value": "PENDING", "label": "Pending"},
    {"value": "APPROVED", "label": "Approved"},
    {"value": "REJECTED", "label": "Rejected"},
]

ENRICHMENT_GENERATION_STATUS_OPTIONS = [
    {"value": "", "label": "All generation states"},
    {"value": "GENERATED", "label": "Generated"},
    {"value": "FAILED", "label": "Failed"},
]

PASS_REASON_OPTIONS = [
    {
        "value": "TOO_FAR",
        "label": "Too far",
        "blurb": "This helps Woofer route the pet toward adopters who are geographically closer.",
    },
    {
        "value": "TOO_BIG",
        "label": "Too big",
        "blurb": "This helps us route the pet toward homes that can handle the size more comfortably.",
    },
    {
        "value": "TOO_YOUNG",
        "label": "Too young",
        "blurb": "This helps us route the pet toward adopters looking for a younger life stage.",
    },
    {
        "value": "TOO_HIGH_ENERGY",
        "label": "Too much energy",
        "blurb": "This helps us route the pet toward homes that want more activity and stimulation.",
    },
    {
        "value": "NOT_RIGHT_FIT",
        "label": "Not the right fit",
        "blurb": "This tells Woofer the mismatch is about fit, not the pet's worth.",
    },
    {
        "value": "NOT_RIGHT_NOW",
        "label": "Not right now",
        "blurb": "This tells Woofer the timing is off so the pet can stay visible elsewhere.",
    },
    {
        "value": "OTHER",
        "label": "Other",
        "blurb": "Capture a more specific signal that can help place this pet better.",
    },
]


def _payload_error(payload):
    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict):
            return error
    return {}


def _error_copy(status_code, payload):
    error = _payload_error(payload)
    code = str(error.get("code") or "").upper()
    message = str(error.get("message") or "").strip()

    if status_code == 404 or code in {"NOT_FOUND", "PET_NOT_FOUND"}:
        return {
            "title": "That page isn't available right now.",
            "message": "This listing may have been adopted, paused by the rescue, or held while its details are being refreshed.",
        }

    if code == "BACKEND_UNREACHABLE" or status_code >= 500:
        return {
            "title": "We hit a temporary snag.",
            "message": "Woofer could not finish this request right now. Your progress is still safe, and a quick refresh usually does the trick.",
        }

    if message:
        return {
            "title": "We couldn't complete that step.",
            "message": message,
        }

    return {
        "title": "We couldn't complete your request.",
        "message": "Something went off course while Woofer was loading this page.",
    }


def _render_api_error(request, error: WooferAPIError, *, status=502):
    payload = error.payload if isinstance(error.payload, dict) else None
    copy = _error_copy(error.status_code, payload)
    return render(
        request,
        "error.html",
        {
            "status_code": error.status_code,
            "payload": payload,
            "error_title": copy["title"],
            "error_message": copy["message"],
            "error_code": _payload_error(payload).get("code"),
            "request_id": (payload or {}).get("request_id") if isinstance(payload, dict) else None,
            "technical_details": payload if isinstance(payload, dict) else None,
        },
        status=status,
    )


def _selected_labels(options, selected_values):
    labels = {option["value"]: option["label"] for option in options}
    return [labels[value] for value in selected_values if value in labels]


def _profile_payload(profile, *, preferences=None):
    return {
        "home_type": profile.get("home_type") or "OTHER",
        "has_kids": bool(profile.get("has_kids")),
        "has_dogs": bool(profile.get("has_dogs")),
        "has_cats": bool(profile.get("has_cats")),
        "activity_level": profile.get("activity_level") or "MED",
        "experience_level": profile.get("experience_level") or "SOME",
        "home_postal_code": (profile.get("home_postal_code") or "").strip(),
        "preferences": preferences if preferences is not None else (profile.get("preferences", {}) or {}),
    }


def _build_match_profile(profile):
    preferences = profile.get("preferences", {}) or {}
    preferred_species = preferences.get("preferred_species", []) or []
    preferred_sizes = preferences.get("preferred_sizes", []) or []
    preferred_age_groups = preferences.get("preferred_age_groups", []) or []
    max_distance = preferences.get("max_distance_miles")
    home_postal_code = (profile.get("home_postal_code") or "").strip()

    chips = []
    chips.extend(_selected_labels(SPECIES_OPTIONS, preferred_species))
    chips.extend(_selected_labels(SIZE_OPTIONS, preferred_sizes))
    chips.extend(_selected_labels(AGE_OPTIONS, preferred_age_groups))

    if max_distance:
        chips.append(f"Within {max_distance} miles")
    if home_postal_code:
        chips.append(f"Near {home_postal_code}")
    if preferences.get("open_to_foster"):
        chips.append("Open to fostering")

    return {
        "chips": chips,
        "is_personalized": bool(
            preferred_species or preferred_sizes or preferred_age_groups or max_distance or home_postal_code
        ),
        "selected_species": preferred_species,
        "selected_sizes": preferred_sizes,
        "selected_age_groups": preferred_age_groups,
        "max_distance_miles": max_distance,
        "home_postal_code": home_postal_code,
        "open_to_foster": bool(preferences.get("open_to_foster")),
    }


def _normalize_feed_mode(requested_mode):
    valid_modes = {mode["value"] for mode in FEED_MODES}
    candidate = (requested_mode or "best_match").strip().lower()
    if candidate not in valid_modes:
        return "best_match"
    return candidate


def _build_feed_modes(selected_mode):
    items = []
    for mode in FEED_MODES:
        mode_item = dict(mode)
        mode_item["selected"] = mode_item["value"] == selected_mode
        mode_item["href"] = f"/?{urlencode({'mode': mode_item['value']})}"
        items.append(mode_item)
    return items


def _selected_feed_mode(feed_modes, selected_mode):
    return next((mode for mode in feed_modes if mode["value"] == selected_mode), feed_modes[0])


def _build_pass_reason_options(selected_reason=None):
    items = []
    for option in PASS_REASON_OPTIONS:
        item = dict(option)
        item["selected"] = item["value"] == selected_reason
        items.append(item)
    return items


def _normalize_compare_pet_ids(pet_ids):
    normalized = []
    seen = set()
    for pet_id in pet_ids or []:
        candidate = str(pet_id).strip()
        if not candidate or candidate in seen:
            continue
        seen.add(candidate)
        normalized.append(candidate)
    return normalized


def _compare_params(pet_ids):
    return [("pet_id", pet_id) for pet_id in pet_ids]


def _continue_browsing_matches(*, exclude_pet_id=None, limit=3):
    try:
        api_result = api_get("/api/v1/pets", params={"limit": 6, "mode": "best_match"})
    except WooferAPIError:
        return []

    items = []
    for pet in api_result.get("data", {}).get("items", []):
        pet_id = str(pet.get("pet_id") or "")
        if exclude_pet_id and pet_id == str(exclude_pet_id):
            continue
        items.append(pet)
        if len(items) >= limit:
            break
    return items


def _build_application_dashboard(items):
    dashboard = {
        "total": len(items),
        "action_required_count": 0,
        "waiting_count": 0,
        "follow_up_count": 0,
    }

    for item in items:
        journey = item.get("journey", {}) or {}
        tone = (journey.get("tone") or "").strip()
        if tone == "action_required":
            dashboard["action_required_count"] += 1
        elif tone == "follow_up":
            dashboard["follow_up_count"] += 1
        else:
            dashboard["waiting_count"] += 1

    return dashboard


def _with_message(path, message):
    parts = urlsplit(path or "/")
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query["msg"] = message
    return urlunsplit(("", "", parts.path or "/", urlencode(query), ""))


def _redirect_target(request, default):
    next_url = request.POST.get("next") or request.GET.get("next")
    if isinstance(next_url, str) and next_url.startswith("/"):
        return next_url
    return default


def _liked_pet_ids():
    liked = api_get("/api/v1/interests")
    liked_ids = set()
    for item in liked.get("data", {}).get("items", []):
        pet = item.get("pet", {})
        if pet.get("pet_id"):
            liked_ids.add(pet["pet_id"])
    return liked_ids, liked


def home(request):
    try:
        home_dashboard_result = api_get("/api/v1/dashboard/home")
        home_dashboard = home_dashboard_result.get("data", {}) or {}

        profile_result = api_get("/api/v1/profile")
        profile_data = profile_result.get("data", {}) or {}
        match_profile = _build_match_profile(profile_data)

        requested_mode = _normalize_feed_mode(request.GET.get("mode"))
        api_mode = requested_mode
        feed_mode_note = None
        if requested_mode == "nearby" and not match_profile["home_postal_code"]:
            api_mode = "best_match"
            feed_mode_note = "Add your ZIP code in Match Profile to sort this feed by distance."

        api_result = api_get("/api/v1/pets", params={"limit": 12, "mode": api_mode})
        liked_ids, liked_result = _liked_pet_ids()
        feed_modes = _build_feed_modes(requested_mode)

        return render(
            request,
            "home.html",
            {
                "api_result": api_result,
                "liked_ids": liked_ids,
                "why_shown_copy": WHY_SHOWN_COPY,
                "profile": profile_data,
                "feed_mode": requested_mode,
                "feed_modes": feed_modes,
                "selected_feed_mode": _selected_feed_mode(feed_modes, requested_mode),
                "feed_mode_note": feed_mode_note,
                "shortlist_count": len(liked_result.get("data", {}).get("items", [])),
                "home_dashboard": home_dashboard,
            },
        )
    except WooferAPIError as e:
        return _render_api_error(request, e)


def like_pet(request, pet_id):
    if request.method != "POST":
        return redirect(_redirect_target(request, "/"))

    try:
        redirect_target = _redirect_target(request, "/")
        before, _ = _liked_pet_ids()
        api_post(f"/api/v1/pets/{pet_id}/interest", {})
        if str(pet_id) in before:
            return redirect(_with_message(redirect_target, "already_liked"))
        return redirect(_with_message(redirect_target, "liked"))
    except WooferAPIError as e:
        return _render_api_error(request, e)


def unlike_pet(request, pet_id):
    if request.method != "POST":
        return redirect(_redirect_target(request, "/likes/"))

    try:
        redirect_target = _redirect_target(request, "/likes/")
        api_delete(f"/api/v1/pets/{pet_id}/interest")
        return redirect(_with_message(redirect_target, "removed"))
    except WooferAPIError as e:
        return _render_api_error(request, e)


def apply_pet(request, pet_id):
    try:
        if request.method == "POST":
            applicant_message = (request.POST.get("message") or "").strip()
            if len(applicant_message) > 1000:
                pet_result = api_get(f"/api/v1/pets/{pet_id}")
                pet = (pet_result or {}).get("data") or None
                return render(
                    request,
                    "apply_pet.html",
                    {
                        "pet": pet,
                        "draft_message": applicant_message,
                        "message_error": "Keep your note under 1000 characters so rescues get something concise and useful.",
                    },
                    status=400,
                )

            result = api_post(
                f"/api/v1/pets/{pet_id}/apply",
                {"message": applicant_message, "payload": {}},
            )
            data = result.get("data", {})
            suggestions = _continue_browsing_matches(exclude_pet_id=data.get("pet_id"), limit=3)

            return render(
                request,
                "apply_confirmation.html",
                {
                    "message": "Application tracked in Woofer",
                    "email_status": data.get("email_status"),
                    "disclaimer": "This is not an approval. Woofer keeps the handoff visible here while the rescue takes it from there.",
                    "apply_url": data.get("apply_url"),
                    "apply_hint": data.get("apply_hint"),
                    "pet_name": data.get("pet_name"),
                    "pet_id": data.get("pet_id"),
                    "organization_name": data.get("organization_name"),
                    "organization_location": data.get("organization_location"),
                    "organization_contact_email": data.get("organization_contact_email"),
                    "journey": data.get("journey") or {},
                    "adoption": data.get("adoption") or {},
                    "applicant_message": data.get("applicant_message") or "",
                    "suggested_matches": suggestions,
                },
            )

        api_result = api_get(f"/api/v1/pets/{pet_id}")
        pet = (api_result or {}).get("data") or None
        return render(
            request,
            "apply_pet.html",
            {
                "pet": pet,
                "draft_message": "",
                "message_error": None,
            },
        )
    except WooferAPIError as e:
        return _render_api_error(request, e)


def profile(request):
    try:
        if request.method == "POST":
            current_profile_result = api_get("/api/v1/profile")
            current_profile = current_profile_result.get("data", {}) or {}
            existing_preferences = current_profile.get("preferences", {}) or {}

            preferences = dict(existing_preferences)

            preferred_species = request.POST.getlist("preferred_species")
            preferred_sizes = request.POST.getlist("preferred_sizes")
            preferred_age_groups = request.POST.getlist("preferred_age_groups")
            max_distance_raw = request.POST.get("max_distance_miles", "").strip()

            if preferred_species:
                preferences["preferred_species"] = preferred_species
            else:
                preferences.pop("preferred_species", None)

            if preferred_sizes:
                preferences["preferred_sizes"] = preferred_sizes
            else:
                preferences.pop("preferred_sizes", None)

            if preferred_age_groups:
                preferences["preferred_age_groups"] = preferred_age_groups
            else:
                preferences.pop("preferred_age_groups", None)

            if max_distance_raw:
                preferences["max_distance_miles"] = max_distance_raw
            else:
                preferences.pop("max_distance_miles", None)

            preferences["open_to_foster"] = request.POST.get("open_to_foster") == "on"

            payload = _profile_payload(
                {
                    **current_profile,
                    "home_type": request.POST.get("home_type") or "OTHER",
                    "has_kids": request.POST.get("has_kids") == "on",
                    "has_dogs": request.POST.get("has_dogs") == "on",
                    "has_cats": request.POST.get("has_cats") == "on",
                    "activity_level": request.POST.get("activity_level") or "MED",
                    "experience_level": request.POST.get("experience_level") or "SOME",
                    "home_postal_code": (request.POST.get("home_postal_code") or "").strip(),
                },
                preferences=preferences,
            )

            api_put("/api/v1/profile", payload)
            return redirect("/profile/?msg=saved")

        api_result = api_get("/api/v1/profile")
        profile_data = api_result.get("data", {}) or {}
        match_profile = _build_match_profile(profile_data)

        return render(
            request,
            "profile.html",
            {
                "profile": profile_data,
                "match_profile": match_profile,
                "msg": request.GET.get("msg"),
                "species_options": SPECIES_OPTIONS,
                "size_options": SIZE_OPTIONS,
                "age_options": AGE_OPTIONS,
            },
        )
    except WooferAPIError as e:
        return _render_api_error(request, e)


def applications(request):
    try:
        api_result = api_get("/api/v1/applications")
        items = api_result.get("data", {}).get("items", [])
        return render(
            request,
            "applications.html",
            {
                "items": items,
                "dashboard": _build_application_dashboard(items),
            },
        )
    except WooferAPIError as e:
        return _render_api_error(request, e)


def pass_pet(request, pet_id):
    redirect_target = _redirect_target(request, "/")

    try:
        if request.method == "POST":
            reason_code = (request.POST.get("reason_code") or "").strip()
            payload = {}
            if reason_code:
                payload["reason_code"] = reason_code
                if reason_code == "OTHER":
                    payload["reason_note"] = (request.POST.get("reason_note") or "").strip()

            api_post(f"/api/v1/pets/{pet_id}/pass", payload)
            return redirect(_with_message(redirect_target, "passed"))

        api_result = api_get(f"/api/v1/pets/{pet_id}")
        pet = (api_result or {}).get("data") or None

        return render(
            request,
            "pass_pet.html",
            {
                "pet": pet,
                "next": redirect_target,
                "pass_reason_options": _build_pass_reason_options(request.GET.get("reason_code")),
            },
        )
    except WooferAPIError as e:
        return _render_api_error(request, e)


def likes(request):
    try:
        api_result = api_get("/api/v1/interests")
        items = api_result.get("data", {}).get("items", [])
        return render(
            request,
            "interests.html",
            {
                "items": items,
                "msg": request.GET.get("msg"),
                "likes_count": len(items),
                "max_compare_pets": 4,
            },
        )
    except WooferAPIError as e:
        return _render_api_error(request, e)


def shortlist(request):
    return redirect("/likes/")


def compare_pets(request):
    selected_pet_ids = _normalize_compare_pet_ids(request.GET.getlist("pet_id"))
    if len(selected_pet_ids) < 2:
        return redirect(_with_message("/likes/", "compare_min"))
    if len(selected_pet_ids) > 4:
        return redirect(_with_message("/likes/", "compare_max"))

    try:
        api_result = api_get("/api/v1/pets/compare", params=_compare_params(selected_pet_ids))
        return render(
            request,
            "compare.html",
            {
                "items": api_result.get("data", {}).get("items", []),
                "selected_pet_ids": selected_pet_ids,
                "compare_count": len(selected_pet_ids),
                "why_shown_copy": WHY_SHOWN_COPY,
            },
        )
    except WooferAPIError as e:
        return _render_api_error(request, e)


def interests(request):
    return redirect("/likes/")


def pet_detail(request, pet_id):
    api_result = None
    pet = None
    error = None
    share_url = request.build_absolute_uri()
    is_saved = False
    is_unavailable = False

    try:
        api_result = api_get(f"/api/v1/pets/{pet_id}")
        pet = (api_result or {}).get("data") or None

        if pet:
            liked_ids, _ = _liked_pet_ids()
            is_saved = str(pet.get("pet_id")) in liked_ids
    except WooferAPIError as e:
        payload = e.payload if isinstance(e.payload, dict) else None
        api_result = payload
        error = (payload or {}).get("error") or {"message": str(e)}
        is_unavailable = e.status_code == 404 or str(error.get("code") or "").upper() in {"NOT_FOUND", "PET_NOT_FOUND"}

    return render(
        request,
        "pet_detail.html",
        {
            "api_result": api_result,
            "pet": pet,
            "error": error,
            "share_url": share_url,
            "is_saved": is_saved,
            "is_unavailable": is_unavailable,
            "why_shown_copy": WHY_SHOWN_COPY,
        },
    )


def listing_review(request):
    params = {}
    publish_state = (request.GET.get("publish_state") or "").strip().upper()
    listing_kind = (request.GET.get("listing_kind") or "").strip().upper()

    if publish_state:
        params["publish_state"] = publish_state
    if listing_kind:
        params["listing_kind"] = listing_kind

    try:
        api_result = api_get("/api/v1/dashboard/listing-review", params=params or None)
        dashboard = api_result.get("data", {}) or {}
        return render(
            request,
            "listing_review.html",
            {
                "dashboard": dashboard,
                "summary": dashboard.get("summary", {}) or {},
                "items": dashboard.get("items", []) or [],
                "recent_events": dashboard.get("recent_events", []) or [],
                "filters": dashboard.get("filters", {}) or {},
                "state_options": LISTING_REVIEW_STATE_OPTIONS,
                "kind_options": LISTING_REVIEW_KIND_OPTIONS,
            },
        )
    except WooferAPIError as e:
        return _render_api_error(request, e)


def enrichment_review(request):
    params = {}
    asset_type = (request.GET.get("asset_type") or "").strip().upper()
    review_status = (request.GET.get("review_status") or "").strip().upper()
    generation_status = (request.GET.get("generation_status") or "").strip().upper()
    stale_only = str(request.GET.get("stale_only") or "").strip().lower() in {"1", "true", "yes", "on"}

    if asset_type:
        params["asset_type"] = asset_type
    if review_status:
        params["review_status"] = review_status
    if generation_status:
        params["generation_status"] = generation_status
    if stale_only:
        params["stale_only"] = "1"

    try:
        api_result = api_get("/api/v1/dashboard/enrichment-review", params=params or None)
        dashboard = api_result.get("data", {}) or {}
        return render(
            request,
            "enrichment_review.html",
            {
                "dashboard": dashboard,
                "summary": dashboard.get("summary", {}) or {},
                "items": dashboard.get("items", []) or [],
                "filters": dashboard.get("filters", {}) or {},
                "asset_options": ENRICHMENT_REVIEW_ASSET_OPTIONS,
                "review_status_options": ENRICHMENT_REVIEW_STATUS_OPTIONS,
                "generation_status_options": ENRICHMENT_GENERATION_STATUS_OPTIONS,
                "msg": request.GET.get("msg"),
            },
        )
    except WooferAPIError as e:
        return _render_api_error(request, e)


def enrichment_review_action(request, asset_type, pet_id, action):
    if request.method != "POST":
        return redirect("/review/enrichment/")

    try:
        redirect_target = _redirect_target(request, "/review/enrichment/")
        api_post(
            f"/api/v1/dashboard/enrichment-review/{asset_type}/{pet_id}/{action}",
            {},
        )
        message = "approved" if str(action).strip().lower() == "approve" else "rejected"
        return redirect(_with_message(redirect_target, message))
    except WooferAPIError as e:
        return _render_api_error(request, e)


def foster(request):
    try:
        api_result = api_get("/api/v1/profile")
        profile = api_result.get("data", {}) or {}
        preferences = profile.get("preferences", {}) or {}
        foster_open = bool(preferences.get("open_to_foster", False))

        return render(
            request,
            "foster.html",
            {
                "profile": profile,
                "foster_open": foster_open,
            },
        )
    except WooferAPIError as e:
        return _render_api_error(request, e)


def learn(request):
    return render(request, "learn.html")


def stories(request):
    return render(request, "stories.html")


def community(request):
    return render(request, "community.html")
