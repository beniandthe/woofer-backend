from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string

from .api_client import (
    WooferAPIError,
    api_delete,
    api_get,
    api_login,
    api_logout,
    api_post,
    api_put,
    api_signup,
    backend_access_available,
    clear_backend_auth,
    get_backend_account,
    has_backend_session,
)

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

HOUSING_STATUS_OPTIONS = [
    {"value": "OWN", "label": "I own my home"},
    {"value": "RENT", "label": "I rent"},
    {"value": "OTHER", "label": "Something else"},
]

WORK_SCHEDULE_OPTIONS = [
    {"value": "REMOTE", "label": "Remote"},
    {"value": "HYBRID", "label": "Hybrid"},
    {"value": "ONSITE", "label": "Mostly onsite"},
    {"value": "FLEXIBLE", "label": "Flexible"},
    {"value": "SHIFT", "label": "Shift work"},
    {"value": "OTHER", "label": "Something else"},
]

HOME_FEED_PAGE_SIZE = 3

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
    if error.status_code in {401, 403}:
        clear_backend_auth(request)
        return redirect(_login_redirect_path(request))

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
        "housing_status": profile.get("housing_status") or "OTHER",
        "has_kids": bool(profile.get("has_kids")),
        "has_dogs": bool(profile.get("has_dogs")),
        "has_cats": bool(profile.get("has_cats")),
        "work_schedule": profile.get("work_schedule") or "OTHER",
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


def _merge_match_preferences(existing_preferences, request):
    preferences = dict(existing_preferences or {})

    preferred_species = request.POST.getlist("preferred_species")
    preferred_sizes = request.POST.getlist("preferred_sizes")
    preferred_age_groups = request.POST.getlist("preferred_age_groups")
    max_distance_raw = (request.POST.get("max_distance_miles") or "").strip()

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
    return preferences


def _normalize_feed_mode(requested_mode):
    valid_modes = {mode["value"] for mode in FEED_MODES}
    candidate = (requested_mode or "best_match").strip().lower()
    if candidate not in valid_modes:
        return "best_match"
    return candidate


def _feed_return_path(selected_mode):
    if selected_mode == "best_match":
        return "/app/"
    return f"/app/?{urlencode({'mode': selected_mode})}"


def _resolve_home_feed_mode(requested_mode, *, home_postal_code=""):
    api_mode = requested_mode
    feed_mode_note = None

    if requested_mode == "nearby" and not home_postal_code:
        api_mode = "best_match"
        feed_mode_note = "Add your ZIP code in Match Profile to sort this feed by distance."

    return api_mode, feed_mode_note


def _load_home_feed_page(*, request, requested_mode, home_postal_code="", cursor=None, limit=HOME_FEED_PAGE_SIZE):
    api_mode, feed_mode_note = _resolve_home_feed_mode(requested_mode, home_postal_code=home_postal_code)
    params = {"limit": limit, "mode": api_mode}
    if cursor:
        params["cursor"] = cursor
    api_result = api_get("/api/v1/pets", request=request, params=params)
    return api_result, feed_mode_note


def _render_home_feed_items(*, request, items, liked_ids, requested_mode):
    return render_to_string(
        "home_feed_items.html",
        {
            "items": items,
            "liked_ids": liked_ids,
            "feed_return_path": _feed_return_path(requested_mode),
        },
        request=request,
    )


def _build_feed_modes(selected_mode):
    items = []
    for mode in FEED_MODES:
        mode_item = dict(mode)
        mode_item["selected"] = mode_item["value"] == selected_mode
        mode_item["href"] = f"/app/?{urlencode({'mode': mode_item['value']})}"
        items.append(mode_item)
    return items


def _selected_feed_mode(feed_modes, selected_mode):
    return next((mode for mode in feed_modes if mode["value"] == selected_mode), feed_modes[0])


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


def _continue_browsing_matches(*, request, exclude_pet_id=None, limit=3):
    try:
        api_result = api_get("/api/v1/pets", request=request, params={"limit": 6, "mode": "best_match"})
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


def _login_redirect_path(request):
    next_value = request.get_full_path() if request is not None else "/app/"
    return f"/login/?{urlencode({'next': next_value})}"


def _collect_error_messages(details):
    messages = []
    if isinstance(details, dict):
        for value in details.values():
            messages.extend(_collect_error_messages(value))
    elif isinstance(details, list):
        for value in details:
            messages.extend(_collect_error_messages(value))
    elif details:
        messages.append(str(details))
    return messages


def _auth_form_error(error: WooferAPIError):
    payload = error.payload if isinstance(error.payload, dict) else None
    detail_messages = _collect_error_messages(_payload_error(payload).get("details"))
    if detail_messages:
        return detail_messages[0]
    return _error_copy(error.status_code, payload)["message"]


def _liked_pet_ids(request):
    liked = api_get("/api/v1/interests", request=request)
    liked_ids = set()
    for item in liked.get("data", {}).get("items", []):
        pet = item.get("pet", {})
        if pet.get("pet_id"):
            liked_ids.add(pet["pet_id"])
    return liked_ids, liked


def landing(request):
    if has_backend_session(request):
        return redirect("/app/")

    return render(
        request,
        "landing.html",
        {
            "can_open_app": backend_access_available(request),
            "next_target": "/app/",
        },
    )


def login_view(request):
    if has_backend_session(request):
        return redirect(_redirect_target(request, "/app/"))

    if request.method == "POST":
        email = (request.POST.get("email") or "").strip()
        password = request.POST.get("password") or ""

        try:
            api_login(request, email=email, password=password)
            return redirect(_redirect_target(request, "/app/"))
        except WooferAPIError as error:
            return render(
                request,
                "login.html",
                {
                    "email": email,
                    "error_message": _auth_form_error(error),
                    "next_target": _redirect_target(request, "/app/"),
                },
                status=400 if error.status_code < 500 else 502,
            )

    return render(
        request,
        "login.html",
        {
            "email": "",
            "error_message": None,
            "next_target": _redirect_target(request, "/app/"),
        },
    )


def signup_view(request):
    if has_backend_session(request):
        return redirect(_redirect_target(request, "/app/"))

    if request.method == "POST":
        first_name = (request.POST.get("first_name") or "").strip()
        last_name = (request.POST.get("last_name") or "").strip()
        email = (request.POST.get("email") or "").strip()
        password = request.POST.get("password") or ""

        try:
            api_signup(request, first_name=first_name, last_name=last_name, email=email, password=password)
            return redirect("/account/setup/")
        except WooferAPIError as error:
            return render(
                request,
                "signup.html",
                {
                    "first_name": first_name,
                    "last_name": last_name,
                    "email": email,
                    "error_message": _auth_form_error(error),
                    "next_target": _redirect_target(request, "/account/setup/"),
                },
                status=400 if error.status_code < 500 else 502,
            )

    return render(
        request,
        "signup.html",
        {
            "first_name": "",
            "last_name": "",
            "email": "",
            "error_message": None,
            "next_target": _redirect_target(request, "/account/setup/"),
        },
    )


def logout_view(request):
    if request.method == "POST":
        try:
            api_logout(request)
        except WooferAPIError:
            clear_backend_auth(request)
        return redirect("/?msg=signed_out")

    return redirect("/")


def account_setup(request):
    if not has_backend_session(request):
        return redirect(_login_redirect_path(request))

    try:
        profile_result = api_get("/api/v1/profile", request=request)
        profile_data = profile_result.get("data", {}) or {}
        account = get_backend_account(request) or {}

        if request.method == "POST":
            payload = _profile_payload(
                {
                    **profile_data,
                    "home_type": request.POST.get("home_type") or "OTHER",
                    "housing_status": request.POST.get("housing_status") or "OTHER",
                    "has_kids": request.POST.get("has_kids") == "on",
                    "has_dogs": request.POST.get("has_dogs") == "on",
                    "has_cats": request.POST.get("has_cats") == "on",
                    "home_postal_code": (request.POST.get("home_postal_code") or "").strip(),
                    "work_schedule": request.POST.get("work_schedule") or "OTHER",
                    "activity_level": request.POST.get("activity_level") or "MED",
                    "experience_level": request.POST.get("experience_level") or "SOME",
                },
                preferences=profile_data.get("preferences", {}) or {},
            )

            try:
                api_put("/api/v1/profile", payload, request=request)
                return redirect("/app/?msg=account_setup_saved")
            except WooferAPIError as error:
                if error.status_code >= 500:
                    return _render_api_error(request, error)

                return render(
                    request,
                    "account_setup.html",
                    {
                        "account": account,
                        "profile": payload,
                        "housing_status_options": HOUSING_STATUS_OPTIONS,
                        "work_schedule_options": WORK_SCHEDULE_OPTIONS,
                        "error_message": _auth_form_error(error),
                    },
                    status=400,
                )

        return render(
            request,
            "account_setup.html",
            {
                "account": account,
                "profile": profile_data,
                "housing_status_options": HOUSING_STATUS_OPTIONS,
                "work_schedule_options": WORK_SCHEDULE_OPTIONS,
                "error_message": None,
            },
        )
    except WooferAPIError as error:
        return _render_api_error(request, error)


def home(request):
    try:
        home_dashboard_result = api_get("/api/v1/dashboard/home", request=request)
        home_dashboard = home_dashboard_result.get("data", {}) or {}

        profile_result = api_get("/api/v1/profile", request=request)
        profile_data = profile_result.get("data", {}) or {}
        match_profile = _build_match_profile(profile_data)

        requested_mode = _normalize_feed_mode(request.GET.get("mode"))
        api_result, feed_mode_note = _load_home_feed_page(
            request=request,
            requested_mode=requested_mode,
            home_postal_code=match_profile["home_postal_code"],
        )
        liked_ids, liked_result = _liked_pet_ids(request)
        feed_modes = _build_feed_modes(requested_mode)

        return render(
            request,
            "home.html",
            {
                "api_result": api_result,
                "liked_ids": liked_ids,
                "profile": profile_data,
                "feed_mode": requested_mode,
                "feed_modes": feed_modes,
                "selected_feed_mode": _selected_feed_mode(feed_modes, requested_mode),
                "feed_mode_note": feed_mode_note,
                "shortlist_count": len(liked_result.get("data", {}).get("items", [])),
                "home_dashboard": home_dashboard,
                "feed_page_size": HOME_FEED_PAGE_SIZE,
                "feed_return_path": _feed_return_path(requested_mode),
            },
        )
    except WooferAPIError as e:
        return _render_api_error(request, e)


def home_feed_page(request):
    requested_mode = _normalize_feed_mode(request.GET.get("mode"))
    cursor = (request.GET.get("cursor") or "").strip() or None

    try:
        home_postal_code = ""
        if requested_mode == "nearby":
            profile_result = api_get("/api/v1/profile", request=request)
            profile_data = profile_result.get("data", {}) or {}
            preferences = _build_match_profile(profile_data)
            home_postal_code = preferences.get("home_postal_code", "")

        api_result, _ = _load_home_feed_page(
            request=request,
            requested_mode=requested_mode,
            home_postal_code=home_postal_code,
            cursor=cursor,
        )
        liked_ids, _ = _liked_pet_ids(request)
        items = api_result.get("data", {}).get("items", []) or []

        return JsonResponse(
            {
                "ok": True,
                "html": _render_home_feed_items(
                    request=request,
                    items=items,
                    liked_ids=liked_ids,
                    requested_mode=requested_mode,
                ),
                "count": len(items),
                "next_cursor": api_result.get("data", {}).get("next_cursor"),
            }
        )
    except WooferAPIError as e:
        if e.status_code in {401, 403}:
            clear_backend_auth(request)
            return JsonResponse(
                {
                    "ok": False,
                    "redirect_url": _login_redirect_path(request),
                },
                status=e.status_code or 403,
            )
        copy = _error_copy(e.status_code, e.payload if isinstance(e.payload, dict) else None)
        return JsonResponse(
            {
                "ok": False,
                "error": {
                    "title": copy["title"],
                    "message": copy["message"],
                },
            },
            status=e.status_code or 502,
        )


def like_pet(request, pet_id):
    if request.method != "POST":
        return redirect(_redirect_target(request, "/app/"))

    try:
        redirect_target = _redirect_target(request, "/app/")
        before, _ = _liked_pet_ids(request)
        api_post(f"/api/v1/pets/{pet_id}/interest", {}, request=request)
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
        api_delete(f"/api/v1/pets/{pet_id}/interest", request=request)
        return redirect(_with_message(redirect_target, "removed"))
    except WooferAPIError as e:
        return _render_api_error(request, e)


def apply_pet(request, pet_id):
    try:
        if request.method == "POST":
            applicant_message = (request.POST.get("message") or "").strip()
            if len(applicant_message) > 1000:
                pet_result = api_get(f"/api/v1/pets/{pet_id}", request=request)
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
                request=request,
            )
            data = result.get("data", {})
            suggestions = _continue_browsing_matches(request=request, exclude_pet_id=data.get("pet_id"), limit=3)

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

        api_result = api_get(f"/api/v1/pets/{pet_id}", request=request)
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
            current_profile_result = api_get("/api/v1/profile", request=request)
            current_profile = current_profile_result.get("data", {}) or {}
            preferences = _merge_match_preferences(current_profile.get("preferences", {}) or {}, request)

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

            api_put("/api/v1/profile", payload, request=request)
            return redirect("/profile/?msg=saved")

        api_result = api_get("/api/v1/profile", request=request)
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
        api_result = api_get("/api/v1/applications", request=request)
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


def likes(request):
    try:
        api_result = api_get("/api/v1/interests", request=request)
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
        api_result = api_get("/api/v1/pets/compare", request=request, params=_compare_params(selected_pet_ids))
        return render(
            request,
            "compare.html",
            {
                "items": api_result.get("data", {}).get("items", []),
                "selected_pet_ids": selected_pet_ids,
                "compare_count": len(selected_pet_ids),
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
        api_result = api_get(f"/api/v1/pets/{pet_id}", request=request)
        pet = (api_result or {}).get("data") or None

        if pet:
            liked_ids, _ = _liked_pet_ids(request)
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
        api_result = api_get("/api/v1/dashboard/listing-review", request=request, params=params or None)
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
        api_result = api_get("/api/v1/dashboard/enrichment-review", request=request, params=params or None)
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
            request=request,
        )
        message = "approved" if str(action).strip().lower() == "approve" else "rejected"
        return redirect(_with_message(redirect_target, message))
    except WooferAPIError as e:
        return _render_api_error(request, e)


def foster(request):
    try:
        api_result = api_get("/api/v1/profile", request=request)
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
