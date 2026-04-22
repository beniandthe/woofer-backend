from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .api_client import (
    WooferAPIError,
    api_delete,
    api_get,
    api_login,
    api_logout,
    api_org_login,
    api_org_signup,
    api_post,
    api_post_multipart,
    api_put,
    api_signup,
    backend_access_available,
    clear_backend_auth,
    get_backend_account,
    get_backend_surface,
    has_backend_session,
    set_backend_surface,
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

ACCOUNT_FAQ_ITEMS = [
    {
        "question": "Why does Woofer ask for personal and household details?",
        "answer": "They help Woofer shape better matches and make your application easier for rescues to trust.",
    },
    {
        "question": "What unlocks applications?",
        "answer": "Applications unlock once your contact details, proof of residence, and at least one home photo are on file. Woofer then paces new applications within your current limit.",
    },
    {
        "question": "What does Woofer Verified add?",
        "answer": "Woofer Verified uses Stripe Identity to confirm your government ID and selfie, adds a stronger trust badge, and raises your Woofer application limit.",
    },
    {
        "question": "Is Woofer Verified a background check?",
        "answer": "No. Woofer Verified is an identity trust layer. Background checks are a future goal, not part of the current product.",
    },
]

VERIFICATION_PACKAGE = {
    "name": "Verification setup",
    "price_note": "Free applications with an optional trust upgrade",
    "summary": "A lighter application floor with an optional Woofer Verified badge.",
}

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


def health(request):
    return JsonResponse(
        {
            "ok": True,
            "data": {
                "status": "ok",
                "surface": "web",
            },
        }
    )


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
        "display_name": (profile.get("display_name") or "").strip(),
        "profile_headline": (profile.get("profile_headline") or "").strip(),
        "bio": (profile.get("bio") or "").strip(),
        "hometown_label": (profile.get("hometown_label") or "").strip(),
        "has_fenced_yard": bool(profile.get("has_fenced_yard")),
        "past_pets_summary": (profile.get("past_pets_summary") or "").strip(),
        "primary_caregiver_name": (profile.get("primary_caregiver_name") or "").strip(),
        "secondary_caregiver_name": (profile.get("secondary_caregiver_name") or "").strip(),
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
        "summary_line": ", ".join(chips) if chips else "No specific match filters yet. Woofer is still showing a broad mix.",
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


def _choice_label(options, value, fallback=""):
    labels = {option["value"]: option["label"] for option in options}
    return labels.get(value, fallback)


def _profile_display_name(account, profile):
    display_name = str(profile.get("display_name") or "").strip()
    if display_name:
        return display_name

    full_name = " ".join(
        part.strip()
        for part in [account.get("first_name") or "", account.get("last_name") or ""]
        if part and part.strip()
    )
    if full_name:
        return full_name

    email = str(account.get("email") or "").strip()
    if email:
        return email.split("@", 1)[0].replace(".", " ").replace("_", " ").title()
    return "Woofer parent"


def _profile_initials(display_name):
    tokens = [token for token in str(display_name or "").replace("-", " ").split() if token]
    if len(tokens) >= 2:
        return f"{tokens[0][0]}{tokens[1][0]}".upper()
    if tokens:
        return tokens[0][:2].upper()
    return "WP"


def _profile_joined_label(account):
    raw_value = str(account.get("created_at") or "").strip()
    if not raw_value:
        return ""

    parsed = parse_datetime(raw_value)
    if parsed is None:
        return ""
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
    return f"Joined {timezone.localtime(parsed).strftime('%b %Y')}"


def _build_profile_preview_facts(profile):
    facts = []
    home_type_label = {
        "APARTMENT": "Apartment home",
        "HOUSE": "House home",
        "OTHER": "Home setup shared privately",
    }.get(str(profile.get("home_type") or "").upper(), "Home setup shared privately")
    housing_status_label = _choice_label(HOUSING_STATUS_OPTIONS, profile.get("housing_status"), "")
    work_schedule_label = _choice_label(WORK_SCHEDULE_OPTIONS, profile.get("work_schedule"), "")
    activity_label = {
        "LOW": "Lower-key daily rhythm",
        "MED": "Balanced daily rhythm",
        "HIGH": "Active daily rhythm",
    }.get(str(profile.get("activity_level") or "").upper(), "")
    experience_label = {
        "NEW": "New to pet parenting",
        "SOME": "Some pet experience",
        "EXPERIENCED": "Experienced pet parent",
    }.get(str(profile.get("experience_level") or "").upper(), "")

    if housing_status_label:
        facts.append(f"{home_type_label} · {housing_status_label}")
    else:
        facts.append(home_type_label)

    household_bits = []
    if profile.get("has_kids"):
        household_bits.append("kids")
    if profile.get("has_dogs"):
        household_bits.append("dogs")
    if profile.get("has_cats"):
        household_bits.append("cats")
    if household_bits:
        facts.append(f"Household includes {', '.join(household_bits)}.")
    else:
        facts.append("No kids or resident pets listed yet.")

    if profile.get("has_fenced_yard"):
        facts.append("Fenced yard noted on the profile.")

    if work_schedule_label or activity_label or experience_label:
        cadence_bits = [bit for bit in [work_schedule_label, activity_label, experience_label] if bit]
        facts.append(" · ".join(cadence_bits))

    caregiver_bits = []
    primary = str(profile.get("primary_caregiver_name") or "").strip()
    secondary = str(profile.get("secondary_caregiver_name") or "").strip()
    if primary:
        caregiver_bits.append(f"Primary caregiver: {primary}")
    if secondary:
        caregiver_bits.append(f"Secondary caregiver: {secondary}")
    if caregiver_bits:
        facts.append(" · ".join(caregiver_bits))

    past_pets = str(profile.get("past_pets_summary") or "").strip()
    if past_pets:
        facts.append(f"Past pets: {past_pets}")

    return facts[:5]


def _build_profile_summary(account, profile, *, liked_count, application_count):
    display_name = _profile_display_name(account, profile)
    headline = str(profile.get("profile_headline") or "").strip() or (
        "Building a thoughtful adoption story for rescues now, and a future community presence later."
    )
    bio = str(profile.get("bio") or "").strip() or (
        "This profile is still taking shape. Add a little personality here so rescues and future community threads feel more human from the start."
    )
    hometown_label = str(profile.get("hometown_label") or "").strip()
    joined_label = _profile_joined_label(account)

    meta_bits = [bit for bit in [hometown_label, joined_label] if bit]
    if not meta_bits:
        city = str(profile.get("city") or "").strip()
        state_region = str(profile.get("state_region") or "").strip()
        fallback_location = ", ".join(bit for bit in [city, state_region] if bit)
        if fallback_location:
            meta_bits.append(fallback_location)

    return {
        "display_name": display_name,
        "initials": _profile_initials(display_name),
        "headline": headline,
        "bio": bio,
        "meta_line": " · ".join(meta_bits),
        "stats": [
            {"label": "Active likes", "value": str(liked_count)},
            {"label": "Applications", "value": str(application_count)},
            {"label": "Application ready", "value": _application_ready_label(profile)},
            {"label": "Woofer Verified", "value": _woofer_verified_summary_label(profile)},
        ],
    }


def _build_profile_context(*, account, profile, liked_count, application_count, msg=None, error_message=None):
    match_profile = _build_match_profile(profile)
    return {
        "account": account,
        "profile": profile,
        "profile_summary": _build_profile_summary(
            account,
            profile,
            liked_count=liked_count,
            application_count=application_count,
        ),
        "profile_preview_facts": _build_profile_preview_facts(profile),
        "match_profile": match_profile,
        "msg": msg,
        "error_message": error_message,
        "species_options": SPECIES_OPTIONS,
        "size_options": SIZE_OPTIONS,
        "age_options": AGE_OPTIONS,
        "housing_status_options": HOUSING_STATUS_OPTIONS,
        "work_schedule_options": WORK_SCHEDULE_OPTIONS,
    }


def _selected_home_feed_mode(request, profile):
    requested_mode = request.GET.get("mode")
    if requested_mode:
        return _normalize_feed_mode(requested_mode)

    default_mode = (profile.get("default_feed_mode") or "best_match").strip().lower()
    return _normalize_feed_mode(default_mode)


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


def _account_profile_payload(profile, request):
    return {
        "home_type": request.POST.get("home_type") or (profile.get("home_type") or "OTHER"),
        "housing_status": request.POST.get("housing_status") or (profile.get("housing_status") or "OTHER"),
        "has_kids": request.POST.get("has_kids") == "on",
        "has_dogs": request.POST.get("has_dogs") == "on",
        "has_cats": request.POST.get("has_cats") == "on",
        "phone_number": (request.POST.get("phone_number") or "").strip(),
        "address_line_1": (request.POST.get("address_line_1") or "").strip(),
        "address_line_2": (request.POST.get("address_line_2") or "").strip(),
        "city": (request.POST.get("city") or "").strip(),
        "state_region": (request.POST.get("state_region") or "").strip(),
        "home_postal_code": (request.POST.get("home_postal_code") or "").strip(),
        "work_schedule": request.POST.get("work_schedule") or (profile.get("work_schedule") or "OTHER"),
        "activity_level": request.POST.get("activity_level") or (profile.get("activity_level") or "MED"),
        "experience_level": request.POST.get("experience_level") or (profile.get("experience_level") or "SOME"),
        "notify_new_matches": request.POST.get("notify_new_matches") == "on",
        "notify_application_updates": request.POST.get("notify_application_updates") == "on",
        "notify_liked_pet_updates": request.POST.get("notify_liked_pet_updates") == "on",
        "notify_woofer_tips": request.POST.get("notify_woofer_tips") == "on",
        "default_feed_mode": request.POST.get("default_feed_mode") or (profile.get("default_feed_mode") or "best_match"),
        "play_landing_intro": True,
        "reduced_motion": request.POST.get("reduced_motion") == "on",
        "preferences": profile.get("preferences", {}) or {},
    }


def _verification_tone(status):
    normalized = str(status or "NOT_STARTED").upper()
    if normalized == "VERIFIED":
        return "action-required"
    if normalized == "IN_REVIEW":
        return "waiting"
    return ""


def _can_apply(profile):
    return bool(profile.get("can_apply"))


def _application_ready(profile):
    return bool(profile.get("application_ready"))


def _application_quota(profile):
    quota = profile.get("application_quota", {}) or {}
    return quota if isinstance(quota, dict) else {}


def _application_quota_status(profile):
    quota = _application_quota(profile)
    if not quota or not _application_ready(profile):
        return "Locked"

    remaining = int(quota.get("remaining") or 0)
    if remaining > 0:
        return f"{remaining} left"
    return "Limit reached"


def _application_quota_line(profile):
    quota = _application_quota(profile)
    if not quota or not _application_ready(profile):
        return ""

    remaining = int(quota.get("remaining") or 0)
    limit = int(quota.get("limit") or 0)
    used = int(quota.get("used") or 0)
    window_days = int(quota.get("window_days") or 30)
    tier_code = str(quota.get("tier_code") or "").strip().lower()
    next_reset_label = _format_status_timestamp(
        quota.get("next_reset_at"),
        prefix="Next slot opens",
    )

    if remaining > 0:
        noun = "application" if remaining == 1 else "applications"
        return f"{remaining} of {limit} {noun} left in your current {window_days}-day window."

    line = f"You've used {used} of {limit} applications in your current {window_days}-day window."
    if next_reset_label:
        line = f"{line} {next_reset_label}."
    if tier_code == "application_ready":
        line = f"{line} Woofer Verified raises that limit."
    return line


def _payment_status_label(status):
    normalized = str(status or "NONE").upper()
    if normalized == "PAID":
        return "Unlocked"
    if normalized == "PENDING":
        return "Payment Pending"
    return "Locked"


def _application_ready_label(profile):
    return "Ready" if _application_ready(profile) else "Needed"


def _woofer_verified_summary_label(profile):
    payment_status = str(profile.get("verification_payment_status") or "NONE").upper()
    id_status = str(profile.get("id_verification_status") or "NOT_STARTED").upper()

    if id_status == "VERIFIED":
        return "Verified"
    if id_status == "IN_REVIEW":
        return "In Review"
    if payment_status == "PAID":
        return "Ready to verify"
    if payment_status == "PENDING":
        return "Payment Pending"
    return "Locked"


def _woofer_verified(profile):
    id_status = str(profile.get("id_verification_status") or "NOT_STARTED").upper()
    return id_status == "VERIFIED"


def _woofer_verified_active(profile):
    payment_status = str(profile.get("verification_payment_status") or "NONE").upper()
    id_status = str(profile.get("id_verification_status") or "NOT_STARTED").upper()
    return payment_status in {"PAID", "PENDING"} or id_status in {"IN_REVIEW", "VERIFIED"}


def _format_status_timestamp(value, *, prefix):
    raw_value = str(value or "").strip()
    if not raw_value:
        return ""

    parsed = parse_datetime(raw_value)
    if parsed is None:
        return ""
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
    localized = timezone.localtime(parsed)
    return f"{prefix} {localized.strftime('%b %d, %Y')}"


def _build_account_verification_overview(account, profile):
    can_apply = _can_apply(profile)
    application_ready = _application_ready(profile)
    verified_label = _woofer_verified_summary_label(profile)
    id_status = str(profile.get("id_verification_status") or "NOT_STARTED").upper()
    quota_line = _application_quota_line(profile)

    if can_apply and id_status == "VERIFIED":
        headline = "Applications are unlocked and you're Woofer Verified"
        copy = "Your free application-ready profile is complete, and Stripe Identity has added Woofer's strongest trust badge to your account."
    elif can_apply and verified_label in {"Ready to verify", "In Review", "Payment Pending"}:
        headline = "Applications are unlocked"
        copy = "Your free application-ready profile is complete. Woofer Verified is unlocked when you want the extra trust layer."
    elif can_apply:
        headline = "Applications are unlocked"
        copy = "Your contact details, proof of residence, and home photo are on file. Add Woofer Verified if you want a stronger trust signal."
    elif application_ready:
        headline = "Your application-ready profile is complete"
        copy = "Woofer is holding your next application until space opens in your current window. Woofer Verified raises that limit and adds a verified badge."
    elif id_status == "IN_REVIEW":
        headline = "Woofer Verified is in review"
        copy = "Stripe Identity is still processing your verification. Your free application-ready steps stay separate from this paid trust upgrade."
    else:
        headline = "Finish your application-ready profile"
        copy = "Add your contact details, proof of residence, and at least one home photo to unlock applications."

    return {
        "headline": headline,
        "copy": copy,
        "application_status": "Unlocked" if can_apply else ("Limit reached" if application_ready else "Locked"),
        "application_complete": application_ready,
        "verified_status": verified_label,
        "verified_complete": id_status == "VERIFIED",
        "verified_active": _woofer_verified_active(profile),
        "application_meta": quota_line,
        "verified_meta": (
            _format_status_timestamp(
                profile.get("id_verification_verified_at"),
                prefix="Verified on",
            )
            if id_status == "VERIFIED"
            else _format_status_timestamp(
                profile.get("verification_payment_paid_at"),
                prefix="Paid on",
            )
        ),
    }


def _absolute_url(request, path):
    return request.build_absolute_uri(path)


def _build_verified_hub_gate_context(*, hub_name, profile):
    verified_label = _woofer_verified_summary_label(profile)
    if verified_label == "In Review":
        copy = (
            "Stripe Identity is still reviewing your verification. "
            f"{hub_name} will open automatically as soon as Woofer Verified is complete."
        )
        cta_label = "Check verification status"
    elif verified_label == "Ready to verify":
        copy = (
            "Your Woofer Verified payment is already unlocked. "
            f"Finish Stripe Identity to join {hub_name.lower()} with a verified badge."
        )
        cta_label = "Finish Stripe Identity"
    elif verified_label == "Payment Pending":
        copy = (
            "Woofer is still waiting on your payment confirmation. "
            f"As soon as that lands, you can finish Stripe Identity and open {hub_name.lower()}."
        )
        cta_label = "Check Woofer Verified"
    else:
        copy = (
            f"{hub_name} is reserved for Woofer Verified users so the social side of the app stays more accountable, "
            "warmer, and easier to moderate. Your free application-ready profile still works without it."
        )
        cta_label = "Unlock Woofer Verified"

    return {
        "hub_name": hub_name,
        "headline": f"{hub_name} opens with Woofer Verified",
        "copy": copy,
        "verified_status": verified_label,
        "verified_meta": _format_status_timestamp(
            profile.get("id_verification_verified_at"),
            prefix="Verified on",
        ),
        "cta_label": cta_label,
    }


def _render_verified_hub(request, *, template_name, hub_name):
    if not has_backend_session(request):
        return redirect(_login_redirect_path(request))

    try:
        profile_result = api_get("/api/v1/profile", request=request)
    except WooferAPIError as error:
        return _render_api_error(request, error)

    profile = profile_result.get("data", {}) or {}
    if not _woofer_verified(profile):
        return render(
            request,
            "verified_hub_gate.html",
            _build_verified_hub_gate_context(hub_name=hub_name, profile=profile),
            status=403,
        )

    return render(request, template_name)


def _profile_readiness(account, profile):
    required_values = [
        account.get("first_name"),
        account.get("last_name"),
        account.get("email"),
        profile.get("phone_number"),
        profile.get("address_line_1"),
        profile.get("city"),
        profile.get("state_region"),
        profile.get("home_postal_code"),
    ]
    required_booleans = [
        profile.get("housing_status") and profile.get("housing_status") != "OTHER",
        profile.get("work_schedule") and profile.get("work_schedule") != "OTHER",
    ]
    return all(value for value in required_values) and all(required_booleans)


def _verification_readiness_items(account, profile):
    return [
        {
            "label": "Full name on your account",
            "ready": bool(account.get("first_name") and account.get("last_name")),
        },
        {
            "label": "Email and phone number",
            "ready": bool(account.get("email") and profile.get("phone_number")),
        },
        {
            "label": "Street address, city, state, and ZIP",
            "ready": bool(
                profile.get("address_line_1")
                and profile.get("city")
                and profile.get("state_region")
                and profile.get("home_postal_code")
            ),
        },
        {
            "label": "Housing status selected",
            "ready": bool(profile.get("housing_status") and profile.get("housing_status") != "OTHER"),
        },
        {
            "label": "Work schedule selected",
            "ready": bool(profile.get("work_schedule") and profile.get("work_schedule") != "OTHER"),
        },
    ]


def _build_verification_setup(account, profile, payment_catalog=None):
    assets = profile.get("verification_assets", {}) or {}
    counts = assets.get("counts", {}) or {}
    readiness_items = _verification_readiness_items(account, profile)
    payment_catalog = payment_catalog or {}
    full_verification_plan = payment_catalog.get("full_verification", {}) or {}
    payment_status = str(profile.get("verification_payment_status") or "NONE").upper()
    id_status = str(profile.get("id_verification_status") or "NOT_STARTED").upper()
    id_provider = str(profile.get("id_verification_provider") or "").strip()
    id_error = str(profile.get("id_verification_last_error") or "").strip()
    has_identity_session = bool(profile.get("stripe_identity_verification_session_id"))
    identity_ready = bool(
        account.get("first_name")
        and account.get("last_name")
        and account.get("email")
    )
    full_ready = bool(
        all(item["ready"] for item in readiness_items)
        and counts.get("residence_proof")
        and counts.get("home_photos", 0) > 0
    )
    return {
        "package": VERIFICATION_PACKAGE,
        "full_verification_plan": full_verification_plan,
        "can_apply": _can_apply(profile),
        "application_quota": _application_quota(profile),
        "application_quota_line": _application_quota_line(profile),
        "application_ready": full_ready,
        "application_ready_label": "Ready" if full_ready else "Needed",
        "application_status_label": "Unlocked" if _can_apply(profile) else ("Limit reached" if full_ready else "Locked"),
        "readiness_items": readiness_items,
        "identity_ready": identity_ready,
        "full_ready": full_ready,
        "woofer_verified": id_status == "VERIFIED",
        "woofer_verified_label": _woofer_verified_summary_label(profile),
        "id_status": id_status,
        "id_label": id_status.replace("_", " ").title(),
        "id_provider": id_provider,
        "id_error": id_error,
        "id_verified_at": profile.get("id_verification_verified_at"),
        "id_verified_label": _format_status_timestamp(
            profile.get("id_verification_verified_at"),
            prefix="Verified on",
        ),
        "payment_paid_at": profile.get("verification_payment_paid_at"),
        "payment_paid_label": _format_status_timestamp(
            profile.get("verification_payment_paid_at"),
            prefix="Paid on",
        ),
        "has_identity_session": has_identity_session,
        "identity_cta_label": (
            "Verified with Stripe"
            if id_status == "VERIFIED"
            else "Continue with Stripe"
            if has_identity_session
            else "Start Stripe Identity"
        ),
        "full_status": str(profile.get("housing_verification_status") or "NOT_STARTED").upper(),
        "full_label": str(profile.get("housing_verification_status") or "NOT_STARTED").upper().replace("_", " ").title(),
        "payment_status": payment_status,
        "payment_label": _payment_status_label(payment_status),
        "full_payment_unlocked": payment_status == "PAID",
        "assets": assets,
    }


def _build_account_verifications(account, profile):
    profile_ready = _profile_readiness(account, profile)
    assets = profile.get("verification_assets", {}) or {}
    counts = assets.get("counts", {}) or {}
    application_ready = _application_ready(profile)
    readiness_label = "Ready" if profile_ready else "Needs a few details"
    readiness_copy = (
        "Your basic profile is ready for verification."
        if profile_ready
        else "Add your phone number, address, and a few household basics first."
    )

    items = []
    items.append(
        {
            "label": "Application-ready profile",
            "status": "Ready" if application_ready else readiness_label,
            "tone": "action-required" if application_ready else "",
            "copy": (
                "Your contact details, proof of residence, and home photo are all on file."
                if application_ready
                else "Add your phone number, address, and a few household basics first."
            ),
        }
    )
    items.append(
        {
            "label": "Application quota",
            "status": _application_quota_status(profile),
            "tone": "action-required" if _can_apply(profile) else "",
            "copy": (
                _application_quota_line(profile)
                or "Free applications open after your application-ready profile is complete."
            ),
        }
    )
    items.append(
        {
            "label": "Proof of residence",
            "status": "On file" if counts.get("residence_proof") else "Needed",
            "tone": "action-required" if counts.get("residence_proof") else "",
            "copy": "A simple proof that your home details are real and current.",
        }
    )
    items.append(
        {
            "label": "Home photos",
            "status": f"{counts.get('home_photos', 0)} uploaded" if counts.get("home_photos", 0) else "Needed",
            "tone": "action-required" if counts.get("home_photos", 0) else "",
            "copy": "Shows rescues what your space looks like before they reach back out.",
        }
    )
    items.append(
        {
            "label": "Woofer Verified",
            "status": _woofer_verified_summary_label(profile),
            "tone": "action-required" if str(profile.get("id_verification_status") or "").upper() == "VERIFIED" else (
                "waiting" if str(profile.get("id_verification_status") or "").upper() == "IN_REVIEW" else ""
            ),
            "copy": "A one-time Stripe Identity upgrade that raises your application limit and adds a verified badge.",
        }
    )
    items.append(
        {
            "label": "Stripe Identity",
            "status": str(profile.get("id_verification_status") or "NOT_STARTED").upper().replace("_", " ").title(),
            "tone": _verification_tone(str(profile.get("id_verification_status") or "NOT_STARTED").upper()),
            "copy": (
                "Stripe checks a government ID and matching selfie after Woofer Verified is unlocked."
                if str(profile.get("verification_payment_status") or "").upper() == "PAID"
                else "Available after Woofer Verified is unlocked."
            ),
        }
    )
    return items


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


def _parse_amount_to_cents(raw_value):
    safe_value = str(raw_value or "").strip().replace("$", "")
    if not safe_value:
        raise ValueError("Add a payment amount before sending it through Woofer.")
    try:
        amount = Decimal(safe_value)
    except InvalidOperation as exc:
        raise ValueError("Use a valid dollar amount, like 250 or 250.00.") from exc

    if amount <= 0:
        raise ValueError("Use a positive payment amount.")

    return int((amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)) * 100)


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


def _surface_home_path(request):
    return "/org/app/" if get_backend_surface(request) == "org" else "/app/"


def _login_redirect_path(request):
    next_value = request.get_full_path() if request is not None else "/app/"
    return f"/login/?{urlencode({'next': next_value})}"


def _org_login_redirect_path(request):
    next_value = request.get_full_path() if request is not None else "/org/app/"
    return f"/org/login/?{urlencode({'next': next_value})}"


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
        return redirect(_surface_home_path(request))

    return render(
        request,
        "landing.html",
        {
            "can_open_app": backend_access_available(request),
            "next_target": "/app/",
            "play_landing_intro": request.session.get("woofer_play_landing_intro", True),
            "reduce_motion": request.session.get("woofer_reduce_motion", False),
        },
    )


def login_view(request):
    if has_backend_session(request):
        return redirect(_redirect_target(request, _surface_home_path(request)))

    if request.method == "POST":
        email = (request.POST.get("email") or "").strip()
        password = request.POST.get("password") or ""

        try:
            api_login(request, email=email, password=password)
            set_backend_surface(request, "adopter")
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
        return redirect(_redirect_target(request, _surface_home_path(request)))

    if request.method == "POST":
        first_name = (request.POST.get("first_name") or "").strip()
        last_name = (request.POST.get("last_name") or "").strip()
        email = (request.POST.get("email") or "").strip()
        password = request.POST.get("password") or ""

        try:
            api_signup(request, first_name=first_name, last_name=last_name, email=email, password=password)
            set_backend_surface(request, "adopter")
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


def org_access(request):
    if has_backend_session(request) and get_backend_surface(request) == "org":
        return redirect("/org/app/")
    return render(
        request,
        "org_access.html",
        {
            "org_waitlist_email": "hello@woofer.app",
            "error_message": None,
        },
    )


def org_login_view(request):
    if has_backend_session(request) and get_backend_surface(request) == "org":
        return redirect(_redirect_target(request, "/org/app/"))

    if request.method == "POST":
        email = (request.POST.get("email") or "").strip()
        password = request.POST.get("password") or ""

        try:
            api_org_login(request, email=email, password=password)
            set_backend_surface(request, "org")
            return redirect(_redirect_target(request, "/org/app/"))
        except WooferAPIError as error:
            return render(
                request,
                "org_login.html",
                {
                    "email": email,
                    "error_message": _auth_form_error(error),
                    "next_target": _redirect_target(request, "/org/app/"),
                },
                status=400 if error.status_code < 500 else 502,
            )

    return render(
        request,
        "org_login.html",
        {
            "email": "",
            "error_message": None,
            "next_target": _redirect_target(request, "/org/app/"),
        },
    )


def org_signup_view(request):
    if has_backend_session(request) and get_backend_surface(request) == "org":
        return redirect(_redirect_target(request, "/org/app/"))

    if request.method == "POST":
        first_name = (request.POST.get("first_name") or "").strip()
        last_name = (request.POST.get("last_name") or "").strip()
        email = (request.POST.get("email") or "").strip()
        password = request.POST.get("password") or ""
        organization_name = (request.POST.get("organization_name") or "").strip()
        website_url = (request.POST.get("website_url") or "").strip()
        location = (request.POST.get("location") or "").strip()

        try:
            api_org_signup(
                request,
                first_name=first_name,
                last_name=last_name,
                email=email,
                password=password,
                organization_name=organization_name,
                website_url=website_url,
                location=location,
            )
            set_backend_surface(request, "org")
            return redirect("/org/app/")
        except WooferAPIError as error:
            return render(
                request,
                "org_signup.html",
                {
                    "first_name": first_name,
                    "last_name": last_name,
                    "email": email,
                    "organization_name": organization_name,
                    "website_url": website_url,
                    "location": location,
                    "error_message": _auth_form_error(error),
                    "next_target": _redirect_target(request, "/org/app/"),
                },
                status=400 if error.status_code < 500 else 502,
            )

    return render(
        request,
        "org_signup.html",
        {
            "first_name": "",
            "last_name": "",
            "email": "",
            "organization_name": "",
            "website_url": "",
            "location": "",
            "error_message": None,
            "next_target": _redirect_target(request, "/org/app/"),
        },
    )


def org_dashboard(request):
    if not has_backend_session(request):
        return redirect(_org_login_redirect_path(request))

    set_backend_surface(request, "org")
    try:
        api_result = api_get("/api/v1/org/dashboard", request=request)
        dashboard = (api_result or {}).get("data") or {}
        return render(
            request,
            "org_dashboard.html",
            {
                "dashboard": dashboard,
                "msg": request.GET.get("msg"),
                "error_message": None,
            },
        )
    except WooferAPIError as error:
        if error.status_code >= 500:
            return _render_api_error(request, error)
        return render(
            request,
            "org_access.html",
            {
                "org_waitlist_email": "hello@woofer.app",
                "error_message": _auth_form_error(error),
            },
            status=403,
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


def account(request):
    if not has_backend_session(request):
        return redirect(_login_redirect_path(request))

    try:
        account_result = api_get("/api/v1/me", request=request)
        account_data = account_result.get("data", {}) or {}
        profile_result = api_get("/api/v1/profile", request=request)
        profile_data = profile_result.get("data", {}) or {}

        if request.method == "POST":
            account_payload = {
                "first_name": (request.POST.get("first_name") or "").strip(),
                "last_name": (request.POST.get("last_name") or "").strip(),
                "email": (request.POST.get("email") or "").strip(),
            }
            profile_payload = _account_profile_payload(profile_data, request)

            try:
                api_put("/api/v1/me", account_payload, request=request)
                api_put("/api/v1/profile", profile_payload, request=request)
                request.session["woofer_play_landing_intro"] = bool(profile_payload.get("play_landing_intro"))
                request.session["woofer_reduce_motion"] = bool(profile_payload.get("reduced_motion"))
                request.session.modified = True
                return redirect("/account/?msg=saved")
            except WooferAPIError as error:
                if error.status_code >= 500:
                    return _render_api_error(request, error)

                error_profile = {**profile_data, **profile_payload}
                return render(
                    request,
                    "account.html",
                    {
                        "account": account_payload,
                        "profile": error_profile,
                        "msg": request.GET.get("msg"),
                        "error_message": _auth_form_error(error),
                        "housing_status_options": HOUSING_STATUS_OPTIONS,
                        "work_schedule_options": WORK_SCHEDULE_OPTIONS,
                        "feed_modes": FEED_MODES,
                        "verification_items": _build_account_verifications(account_payload, error_profile),
                        "verification_overview": _build_account_verification_overview(account_payload, error_profile),
                        "faq_items": ACCOUNT_FAQ_ITEMS,
                    },
                    status=400,
                )

        return render(
            request,
            "account.html",
            {
                "account": account_data,
                "profile": profile_data,
                "msg": request.GET.get("msg"),
                "error_message": None,
                "housing_status_options": HOUSING_STATUS_OPTIONS,
                "work_schedule_options": WORK_SCHEDULE_OPTIONS,
                "feed_modes": FEED_MODES,
                "verification_items": _build_account_verifications(account_data, profile_data),
                "verification_overview": _build_account_verification_overview(account_data, profile_data),
                "faq_items": ACCOUNT_FAQ_ITEMS,
            },
        )
    except WooferAPIError as error:
        return _render_api_error(request, error)


def account_verification(request):
    if not has_backend_session(request):
        return redirect(_login_redirect_path(request))

    try:
        payment_state = (request.GET.get("payment") or "").strip().lower()
        session_id = (request.GET.get("session_id") or "").strip()
        identity_state = (request.GET.get("identity") or "").strip().lower()
        if payment_state == "success" and session_id:
            try:
                api_post("/api/v1/payments/confirm", {"session_id": session_id}, request=request)
            except WooferAPIError as error:
                if error.status_code >= 500:
                    return _render_api_error(request, error)
                return redirect("/account/verification/?msg=payment_incomplete")
            return redirect("/account/verification/?msg=payment_success")
        if payment_state == "cancelled":
            return redirect("/account/verification/?msg=payment_cancelled")
        if identity_state == "return":
            try:
                confirm_result = api_post(
                    "/api/v1/profile/verification/id/confirm",
                    {},
                    request=request,
                )
            except WooferAPIError as error:
                if error.status_code >= 500:
                    return _render_api_error(request, error)
                return redirect("/account/verification/?msg=identity_retry")
            confirmed_profile = (confirm_result.get("data", {}) or {})
            id_status = str(
                confirmed_profile.get("id_verification_status") or "NOT_STARTED"
            ).upper()
            if id_status == "VERIFIED":
                return redirect("/account/verification/?msg=identity_verified")
            if id_status == "IN_REVIEW":
                return redirect("/account/verification/?msg=identity_reviewing")
            return redirect("/account/verification/?msg=identity_retry")

        account_result = api_get("/api/v1/me", request=request)
        account_data = account_result.get("data", {}) or {}
        profile_result = api_get("/api/v1/profile", request=request)
        profile_data = profile_result.get("data", {}) or {}
        payment_catalog = (api_get("/api/v1/payments/plans", request=request).get("data", {}) or {})
        setup = _build_verification_setup(account_data, profile_data, payment_catalog)

        if request.method == "POST":
            action = (request.POST.get("action") or "").strip()
            try:
                if action == "start_full_verification_checkout":
                    success_url = _absolute_url(
                        request,
                        "/account/verification/?payment=success&session_id={CHECKOUT_SESSION_ID}",
                    )
                    cancel_url = _absolute_url(
                        request,
                        "/account/verification/?payment=cancelled",
                    )
                    checkout_result = api_post(
                        "/api/v1/payments/full-verification/checkout",
                        {
                            "success_url": success_url,
                            "cancel_url": cancel_url,
                        },
                        request=request,
                    )
                    checkout_url = (
                        (checkout_result.get("data", {}) or {}).get("checkout_url") or ""
                    )
                    if checkout_url:
                        return redirect(checkout_url)
                    raise WooferAPIError(
                        400,
                        {"error": {"details": {"payment": ["Woofer could not open Stripe Checkout."]}}},
                    )
                if action == "start_identity_verification":
                    return_url = _absolute_url(
                        request,
                        "/account/verification/?identity=return",
                    )
                    identity_result = api_post(
                        "/api/v1/profile/verification/id/start",
                        {"return_url": return_url},
                        request=request,
                    )
                    verification_url = (
                        (identity_result.get("data", {}) or {}).get("verification_url")
                        or ""
                    )
                    if verification_url:
                        return redirect(verification_url)
                    raise WooferAPIError(
                        400,
                        {
                            "error": {
                                "details": {
                                    "verification": [
                                        "Woofer could not open Stripe Identity."
                                    ]
                                }
                            }
                        },
                    )
                if action == "upload_residence_proof":
                    uploaded = request.FILES.get("residence_proof")
                    if not uploaded:
                        raise WooferAPIError(400, {"error": {"details": {"file": ["Choose a proof-of-residence file first."]}}})
                    api_post_multipart(
                        "/api/v1/profile/verification-assets",
                        form_body={"kind": "RESIDENCE_PROOF"},
                        files={
                            "file": (
                                getattr(uploaded, "name", "proof-of-residence"),
                                uploaded,
                                getattr(uploaded, "content_type", "application/octet-stream"),
                            )
                        },
                        request=request,
                    )
                    return redirect("/account/verification/?msg=residence_uploaded")
                if action == "upload_home_photo":
                    uploaded = request.FILES.get("home_photo")
                    if not uploaded:
                        raise WooferAPIError(400, {"error": {"details": {"file": ["Choose a home photo first."]}}})
                    api_post_multipart(
                        "/api/v1/profile/verification-assets",
                        form_body={"kind": "HOME_PHOTO"},
                        files={
                            "file": (
                                getattr(uploaded, "name", "home-photo"),
                                uploaded,
                                getattr(uploaded, "content_type", "application/octet-stream"),
                            )
                        },
                        request=request,
                    )
                    return redirect("/account/verification/?msg=home_photo_uploaded")
                if action == "delete_residence_proof":
                    asset_id = (request.POST.get("asset_id") or "").strip()
                    if not asset_id:
                        raise WooferAPIError(400, {"error": {"details": {"asset": ["That proof-of-residence file could not be found."]}}})
                    api_delete(f"/api/v1/profile/verification-assets/{asset_id}", request=request)
                    return redirect("/account/verification/?msg=residence_removed")
                if action == "delete_home_photo":
                    asset_id = (request.POST.get("asset_id") or "").strip()
                    if not asset_id:
                        raise WooferAPIError(400, {"error": {"details": {"asset": ["That home photo could not be found."]}}})
                    api_delete(f"/api/v1/profile/verification-assets/{asset_id}", request=request)
                    return redirect("/account/verification/?msg=home_photo_removed")
                if action == "submit_full":
                    api_post("/api/v1/profile/verification/full-submit", {}, request=request)
                    return redirect("/account/verification/?msg=full_submitted")
            except WooferAPIError as error:
                if error.status_code >= 500:
                    return _render_api_error(request, error)

                return render(
                    request,
                    "account_verification.html",
                    {
                        "account": account_data,
                        "profile": profile_data,
                        "setup": setup,
                        "payment_catalog": payment_catalog,
                        "msg": request.GET.get("msg"),
                        "error_message": _auth_form_error(error),
                        },
                        status=400,
                    )
            return redirect("/account/verification/")

        return render(
            request,
            "account_verification.html",
            {
                "account": account_data,
                "profile": profile_data,
                "setup": setup,
                "payment_catalog": payment_catalog,
                "msg": request.GET.get("msg"),
                "error_message": None,
            },
        )
    except WooferAPIError as error:
        return _render_api_error(request, error)


def support(request):
    try:
        payment_state = (request.GET.get("payment") or "").strip().lower()
        session_id = (request.GET.get("session_id") or "").strip()
        if payment_state == "success" and session_id:
            try:
                api_post("/api/v1/payments/confirm", {"session_id": session_id}, request=request)
            except WooferAPIError as error:
                if error.status_code >= 500:
                    return _render_api_error(request, error)
                return redirect("/support/?msg=payment_incomplete")
            return redirect("/support/?msg=payment_success")
        if payment_state == "cancelled":
            return redirect("/support/?msg=payment_cancelled")

        payment_catalog = (api_get("/api/v1/payments/plans", request=request).get("data", {}) or {})
        account = get_backend_account(request) or {}

        if request.method == "POST":
            action = (request.POST.get("action") or "").strip()
            if action == "start_donation_checkout":
                amount_cents = int(request.POST.get("amount_cents") or 0)
                success_url = _absolute_url(
                    request,
                    "/support/?payment=success&session_id={CHECKOUT_SESSION_ID}",
                )
                cancel_url = _absolute_url(request, "/support/?payment=cancelled")
                try:
                    checkout_result = api_post(
                        "/api/v1/payments/donations/checkout",
                        {
                            "amount_cents": amount_cents,
                            "success_url": success_url,
                            "cancel_url": cancel_url,
                        },
                        request=request,
                    )
                    checkout_url = (
                        (checkout_result.get("data", {}) or {}).get("checkout_url") or ""
                    )
                    if checkout_url:
                        return redirect(checkout_url)
                    raise WooferAPIError(
                        400,
                        {"error": {"details": {"payment": ["Woofer could not open Stripe Checkout."]}}},
                    )
                except WooferAPIError as error:
                    if error.status_code >= 500:
                        return _render_api_error(request, error)
                    return render(
                        request,
                        "support.html",
                        {
                            "account": account,
                            "payment_catalog": payment_catalog,
                            "msg": request.GET.get("msg"),
                            "error_message": _auth_form_error(error),
                        },
                        status=400,
                    )

        return render(
            request,
            "support.html",
            {
                "account": account,
                "payment_catalog": payment_catalog,
                "msg": request.GET.get("msg"),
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

        requested_mode = _selected_home_feed_mode(request, profile_data)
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
        profile_result = api_get("/api/v1/profile", request=request)
        profile = (profile_result or {}).get("data") or {}
        can_apply = bool(profile.get("can_apply"))
        application_ready = _application_ready(profile)
        application_quota = _application_quota(profile)
        application_quota_line = _application_quota_line(profile)

        if request.method == "POST":
            if not can_apply:
                pet_result = api_get(f"/api/v1/pets/{pet_id}", request=request)
                pet = (pet_result or {}).get("data") or None
                return render(
                    request,
                    "apply_pet.html",
                    {
                        "pet": pet,
                        "draft_message": "",
                        "message_error": None,
                        "can_apply": False,
                        "application_ready": application_ready,
                        "application_quota": application_quota,
                        "application_quota_line": application_quota_line,
                    },
                    status=403,
                )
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
                        "can_apply": can_apply,
                        "application_ready": application_ready,
                        "application_quota": application_quota,
                        "application_quota_line": application_quota_line,
                    },
                    status=400,
                )

            try:
                result = api_post(
                    f"/api/v1/pets/{pet_id}/apply",
                    {"message": applicant_message, "payload": {}},
                    request=request,
                )
            except WooferAPIError as error:
                if error.status_code >= 500:
                    return _render_api_error(request, error)

                pet_result = api_get(f"/api/v1/pets/{pet_id}", request=request)
                pet = (pet_result or {}).get("data") or None
                refreshed_profile_result = api_get("/api/v1/profile", request=request)
                refreshed_profile = (refreshed_profile_result or {}).get("data") or {}
                return render(
                    request,
                    "apply_pet.html",
                    {
                        "pet": pet,
                        "draft_message": applicant_message,
                        "message_error": _auth_form_error(error),
                        "can_apply": bool(refreshed_profile.get("can_apply")),
                        "application_ready": _application_ready(refreshed_profile),
                        "application_quota": _application_quota(refreshed_profile),
                        "application_quota_line": _application_quota_line(refreshed_profile),
                    },
                    status=error.status_code or 400,
                )
            data = result.get("data", {})
            suggestions = _continue_browsing_matches(request=request, exclude_pet_id=data.get("pet_id"), limit=3)

            return render(
                request,
                "apply_confirmation.html",
                {
                    "message": "Application tracked in Woofer",
                    "application_id": data.get("application_id"),
                    "email_status": data.get("email_status"),
                    "disclaimer": "This is not an approval. Woofer keeps the handoff visible here while the rescue takes it from there.",
                    "apply_url": data.get("apply_url"),
                    "apply_hint": data.get("apply_hint"),
                    "pet_name": data.get("pet_name"),
                    "pet_id": data.get("pet_id"),
                    "organization_name": data.get("organization_name"),
                    "organization_location": data.get("organization_location"),
                    "organization_contact_email": data.get("organization_contact_email"),
                    "organization_review": data.get("organization_review") or {},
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
                "can_apply": can_apply,
                "application_ready": application_ready,
                "application_quota": application_quota,
                "application_quota_line": application_quota_line,
            },
        )
    except WooferAPIError as e:
        return _render_api_error(request, e)


def profile(request):
    if not has_backend_session(request):
        return redirect(_login_redirect_path(request))

    try:
        account_result = api_get("/api/v1/me", request=request)
        account_data = account_result.get("data", {}) or {}
        current_profile_result = api_get("/api/v1/profile", request=request)
        current_profile = current_profile_result.get("data", {}) or {}

        if request.method == "POST":
            preferences = _merge_match_preferences(current_profile.get("preferences", {}) or {}, request)

            payload = _profile_payload(
                {
                    **current_profile,
                    "display_name": (request.POST.get("display_name") or "").strip(),
                    "profile_headline": (request.POST.get("profile_headline") or "").strip(),
                    "bio": (request.POST.get("bio") or "").strip(),
                    "hometown_label": (request.POST.get("hometown_label") or "").strip(),
                    "home_type": request.POST.get("home_type") or "OTHER",
                    "housing_status": request.POST.get("housing_status") or "OTHER",
                    "has_kids": request.POST.get("has_kids") == "on",
                    "has_dogs": request.POST.get("has_dogs") == "on",
                    "has_cats": request.POST.get("has_cats") == "on",
                    "has_fenced_yard": request.POST.get("has_fenced_yard") == "on",
                    "primary_caregiver_name": (request.POST.get("primary_caregiver_name") or "").strip(),
                    "secondary_caregiver_name": (request.POST.get("secondary_caregiver_name") or "").strip(),
                    "past_pets_summary": (request.POST.get("past_pets_summary") or "").strip(),
                    "work_schedule": request.POST.get("work_schedule") or "OTHER",
                    "activity_level": request.POST.get("activity_level") or "MED",
                    "experience_level": request.POST.get("experience_level") or "SOME",
                    "home_postal_code": (request.POST.get("home_postal_code") or "").strip(),
                },
                preferences=preferences,
            )

            try:
                api_put("/api/v1/profile", payload, request=request)
                return redirect("/profile/?msg=saved")
            except WooferAPIError as error:
                if error.status_code >= 500:
                    return _render_api_error(request, error)

                interests_result = api_get("/api/v1/interests", request=request)
                applications_result = api_get("/api/v1/applications", request=request)
                context = _build_profile_context(
                    account=account_data,
                    profile=payload,
                    liked_count=len(interests_result.get("data", {}).get("items", []) or []),
                    application_count=len(applications_result.get("data", {}).get("items", []) or []),
                    msg=request.GET.get("msg"),
                    error_message=_auth_form_error(error),
                )
                return render(request, "profile.html", context, status=400)

        interests_result = api_get("/api/v1/interests", request=request)
        applications_result = api_get("/api/v1/applications", request=request)

        return render(
            request,
            "profile.html",
            _build_profile_context(
                account=account_data,
                profile=current_profile,
                liked_count=len(interests_result.get("data", {}).get("items", []) or []),
                application_count=len(applications_result.get("data", {}).get("items", []) or []),
                msg=request.GET.get("msg"),
                error_message=None,
            ),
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


def application_detail(request, application_id):
    if not has_backend_session(request):
        return redirect(_login_redirect_path(request))

    status_message = request.GET.get("msg")
    error_message = None

    try:
        if (
            request.method == "GET"
            and str(request.GET.get("payment") or "").strip().lower() == "success"
            and str(request.GET.get("session_id") or "").strip()
        ):
            try:
                api_post(
                    "/api/v1/applications/payments/confirm",
                    {"session_id": request.GET.get("session_id")},
                    request=request,
                )
                status_message = status_message or "payment_confirmed"
            except WooferAPIError as error:
                if error.status_code >= 500:
                    return _render_api_error(request, error)
                error_message = _auth_form_error(error)

        if request.method == "POST":
            action = (request.POST.get("action") or "").strip().lower()
            if action == "message":
                body = (request.POST.get("body") or "").strip()
                try:
                    api_post(
                        f"/api/v1/applications/{application_id}/messages",
                        {"body": body},
                        request=request,
                    )
                    return redirect(f"/applications/{application_id}/?msg=sent")
                except WooferAPIError as error:
                    if error.status_code >= 500:
                        return _render_api_error(request, error)
                    error_message = _auth_form_error(error)
            elif action == "pay":
                payment_request_id = (request.POST.get("payment_request_id") or "").strip()
                success_url = (
                    f"{request.build_absolute_uri(f'/applications/{application_id}/')}"
                    "?payment=success&session_id={CHECKOUT_SESSION_ID}"
                )
                cancel_url = f"{request.build_absolute_uri(f'/applications/{application_id}/')}?msg=payment_cancelled"
                try:
                    checkout = api_post(
                        f"/api/v1/applications/payment-requests/{payment_request_id}/checkout",
                        {
                            "success_url": success_url,
                            "cancel_url": cancel_url,
                        },
                        request=request,
                    )
                    checkout_url = ((checkout or {}).get("data") or {}).get("checkout_url", "")
                    if checkout_url:
                        return redirect(checkout_url)
                    error_message = "Woofer could not open that payment checkout yet."
                except WooferAPIError as error:
                    if error.status_code >= 500:
                        return _render_api_error(request, error)
                    error_message = _auth_form_error(error)

        api_result = api_get(f"/api/v1/applications/{application_id}", request=request)
        application = (api_result or {}).get("data") or {}
        return render(
            request,
            "application_detail.html",
            {
                "application": application,
                "msg": status_message,
                "error_message": error_message,
            },
        )
    except WooferAPIError as e:
        return _render_api_error(request, e)


def _organization_application_portal_path(application_id, token):
    return f"/applications/respond/{application_id}/{token}/"


def organization_connect_redirect(request, application_id, token):
    portal_path = _organization_application_portal_path(application_id, token)
    try:
        api_result = api_post(
            f"/api/v1/applications/{application_id}/org/{token}/connect/onboarding",
            {},
            include_dev_auth=False,
        )
        onboarding_url = ((api_result or {}).get("data") or {}).get("onboarding_url", "")
        if onboarding_url:
            return redirect(onboarding_url)
        request.session["org_connect_error"] = (
            "Woofer could not open Stripe onboarding for this rescue yet."
        )
        return redirect(_with_message(portal_path, "connect_error"))
    except WooferAPIError as error:
        if error.status_code >= 500:
            return _render_api_error(request, error)
        request.session["org_connect_error"] = _auth_form_error(error)
        return redirect(_with_message(portal_path, "connect_error"))


def organization_application_portal(request, application_id, token):
    status_message = request.GET.get("msg")
    error_message = None
    draft_message = ""
    draft_title = ""
    draft_instructions = ""
    draft_amount = ""
    portal_path = _organization_application_portal_path(application_id, token)

    try:
        session_connect_error = request.session.pop("org_connect_error", "")
        if session_connect_error:
            error_message = session_connect_error

        if str(request.GET.get("connect") or "").strip().lower() == "return":
            try:
                api_post(
                    f"/api/v1/applications/{application_id}/org/{token}/connect/sync",
                    {},
                    include_dev_auth=False,
                )
                status_message = status_message or "connect_updated"
            except WooferAPIError as error:
                if error.status_code >= 500:
                    return _render_api_error(request, error)
                error_message = _auth_form_error(error)

        if request.method == "POST":
            action = (request.POST.get("action") or "").strip().lower()
            if action == "message":
                draft_message = (request.POST.get("body") or "").strip()
                try:
                    api_post(
                        f"/api/v1/applications/{application_id}/org/{token}/messages",
                        {"body": draft_message},
                        include_dev_auth=False,
                    )
                    return redirect(
                        f"/applications/respond/{application_id}/{token}/?msg=message_sent"
                    )
                except WooferAPIError as error:
                    if error.status_code >= 500:
                        return _render_api_error(request, error)
                    error_message = _auth_form_error(error)
            elif action == "review":
                status_value = (request.POST.get("status") or "").strip().upper()
                try:
                    api_post(
                        f"/api/v1/applications/{application_id}/org/{token}/review",
                        {"status": status_value},
                        include_dev_auth=False,
                    )
                    return redirect(
                        f"/applications/respond/{application_id}/{token}/?msg=review_saved"
                    )
                except WooferAPIError as error:
                    if error.status_code >= 500:
                        return _render_api_error(request, error)
                    error_message = _auth_form_error(error)
            elif action == "payment_request":
                draft_title = (request.POST.get("title") or "").strip()
                draft_instructions = (request.POST.get("instructions") or "").strip()
                draft_amount = (request.POST.get("amount") or "").strip()
                try:
                    amount_cents = _parse_amount_to_cents(draft_amount)
                    api_post(
                        f"/api/v1/applications/{application_id}/org/{token}/payment-requests",
                        {
                            "title": draft_title,
                            "instructions": draft_instructions,
                            "adoption_fee_cents": amount_cents,
                            "currency": "usd",
                        },
                        include_dev_auth=False,
                    )
                    return redirect(
                        f"/applications/respond/{application_id}/{token}/?msg=payment_requested"
                    )
                except ValueError as error:
                    error_message = str(error)
                except WooferAPIError as error:
                    if error.status_code >= 500:
                        return _render_api_error(request, error)
                    error_message = _auth_form_error(error)

        api_result = api_get(
            f"/api/v1/applications/{application_id}/org/{token}",
            include_dev_auth=False,
        )
        application = (api_result or {}).get("data") or {}
        return render(
            request,
            "application_org_portal.html",
            {
                "application": application,
                "msg": status_message,
                "error_message": error_message,
                "draft_message": draft_message,
                "draft_title": draft_title,
                "draft_instructions": draft_instructions,
                "draft_amount": draft_amount,
                "connect_redirect_path": f"{portal_path}payouts/connect/",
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
    can_apply = False

    try:
        api_result = api_get(f"/api/v1/pets/{pet_id}", request=request)
        pet = (api_result or {}).get("data") or None

        if pet:
            liked_ids, _ = _liked_pet_ids(request)
            is_saved = str(pet.get("pet_id")) in liked_ids
            profile_result = api_get("/api/v1/profile", request=request)
            profile = (profile_result or {}).get("data") or {}
            can_apply = bool(profile.get("can_apply"))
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
            "can_apply": can_apply,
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
    return _render_verified_hub(
        request,
        template_name="community.html",
        hub_name="Community",
    )


def privacy(request):
    return render(request, "privacy.html")


def terms(request):
    return render(request, "terms.html")
