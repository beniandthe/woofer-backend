from rest_framework import serializers

from adoption.models import Pet


PREFERRED_SPECIES_CHOICES = [
    Pet.Species.DOG,
    Pet.Species.CAT,
]

PREFERRED_SIZE_CHOICES = ["S", "M", "L", "XL"]
PREFERRED_AGE_GROUP_CHOICES = ["BABY", "YOUNG", "ADULT", "SENIOR"]

MAX_DISTANCE_MIN = 1
MAX_DISTANCE_MAX = 1000


def _normalize_enum_list(raw_value, *, key: str, allowed_values: list[str]) -> list[str]:
    if raw_value in (None, ""):
        return []
    if not isinstance(raw_value, list):
        raise serializers.ValidationError({key: "Must be a list."})

    seen = set()
    cleaned = []
    invalid = []

    for item in raw_value:
        if not isinstance(item, str):
            invalid.append(item)
            continue

        candidate = item.strip().upper()
        if candidate not in allowed_values:
            invalid.append(item)
            continue

        if candidate in seen:
            continue

        seen.add(candidate)
        cleaned.append(candidate)

    if invalid:
        allowed = ", ".join(allowed_values)
        raise serializers.ValidationError({key: f"Contains invalid values. Allowed: {allowed}."})

    order = {value: index for index, value in enumerate(allowed_values)}
    return sorted(cleaned, key=lambda value: order[value])


def _normalize_string_list(raw_value, *, key: str) -> list[str]:
    if raw_value in (None, ""):
        return []
    if not isinstance(raw_value, list):
        raise serializers.ValidationError({key: "Must be a list."})

    seen = set()
    cleaned = []
    for item in raw_value:
        if not isinstance(item, str):
            raise serializers.ValidationError({key: "All values must be strings."})

        candidate = item.strip()
        if not candidate:
            continue

        if candidate in seen:
            continue

        seen.add(candidate)
        cleaned.append(candidate)

    return cleaned


def _normalize_bool(raw_value) -> bool:
    if isinstance(raw_value, bool):
        return raw_value
    if raw_value in (None, ""):
        return False
    if isinstance(raw_value, str):
        value = raw_value.strip().lower()
        if value in {"1", "true", "yes", "on"}:
            return True
        if value in {"0", "false", "no", "off"}:
            return False
    raise serializers.ValidationError("Must be a boolean.")


def _normalize_distance(raw_value):
    if raw_value in (None, ""):
        return None

    try:
        value = int(raw_value)
    except (TypeError, ValueError):
        raise serializers.ValidationError("Must be an integer.")

    if value < MAX_DISTANCE_MIN or value > MAX_DISTANCE_MAX:
        raise serializers.ValidationError(
            f"Must be between {MAX_DISTANCE_MIN} and {MAX_DISTANCE_MAX}."
        )

    return value


def normalize_profile_preferences(raw_preferences):
    if raw_preferences in (None, ""):
        return {}
    if not isinstance(raw_preferences, dict):
        raise serializers.ValidationError("Preferences must be an object.")

    errors = {}
    normalized = {}

    try:
        species = _normalize_enum_list(
            raw_preferences.get("preferred_species"),
            key="preferred_species",
            allowed_values=PREFERRED_SPECIES_CHOICES,
        )
        if species:
            normalized["preferred_species"] = species
    except serializers.ValidationError as exc:
        errors.update(exc.detail)

    try:
        sizes = _normalize_enum_list(
            raw_preferences.get("preferred_sizes"),
            key="preferred_sizes",
            allowed_values=PREFERRED_SIZE_CHOICES,
        )
        if sizes:
            normalized["preferred_sizes"] = sizes
    except serializers.ValidationError as exc:
        errors.update(exc.detail)

    try:
        ages = _normalize_enum_list(
            raw_preferences.get("preferred_age_groups"),
            key="preferred_age_groups",
            allowed_values=PREFERRED_AGE_GROUP_CHOICES,
        )
        if ages:
            normalized["preferred_age_groups"] = ages
    except serializers.ValidationError as exc:
        errors.update(exc.detail)

    try:
        hard_constraints = _normalize_string_list(
            raw_preferences.get("hard_constraints"),
            key="hard_constraints",
        )
        if hard_constraints:
            normalized["hard_constraints"] = hard_constraints
    except serializers.ValidationError as exc:
        errors.update(exc.detail)

    try:
        max_distance_miles = _normalize_distance(raw_preferences.get("max_distance_miles"))
        if max_distance_miles is not None:
            normalized["max_distance_miles"] = max_distance_miles
    except serializers.ValidationError as exc:
        errors["max_distance_miles"] = exc.detail

    try:
        open_to_foster = _normalize_bool(raw_preferences.get("open_to_foster"))
        normalized["open_to_foster"] = open_to_foster
    except serializers.ValidationError as exc:
        errors["open_to_foster"] = exc.detail

    if errors:
        raise serializers.ValidationError(errors)

    return normalized
