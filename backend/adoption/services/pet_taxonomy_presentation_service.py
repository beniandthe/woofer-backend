from __future__ import annotations

from adoption.services.field_normalizer_service import FieldNormalizerService


class PetTaxonomyPresentationService:
    @classmethod
    def build_for_pet(cls, pet) -> dict[str, object]:
        return {
            "breed_label": cls.breed_label(
                primary=getattr(pet, "breed_primary", None),
                secondary=getattr(pet, "breed_secondary", None),
                is_mixed=bool(getattr(pet, "is_mixed", False)),
            ),
            "species_label": cls.species_label(getattr(pet, "species", None)),
            "age_label": cls.age_label(
                getattr(pet, "age_group", None),
                species=getattr(pet, "species", None),
            ),
            "size_label": cls.size_label(getattr(pet, "size", None)),
            "sex_label": cls.sex_label(getattr(pet, "sex", None)),
            "temperament_labels": cls.label_list(getattr(pet, "temperament_tags", None) or []),
            "support_need_labels": cls.label_list(getattr(pet, "special_needs_flags", None) or []),
        }

    @staticmethod
    def breed_label(*, primary, secondary, is_mixed: bool = False) -> str:
        primary_label = FieldNormalizerService.normalize_breed_name(primary)
        secondary_label = FieldNormalizerService.normalize_breed_name(secondary)

        if primary_label and secondary_label:
            if is_mixed:
                return f"{primary_label} / {secondary_label} mix"
            return f"{primary_label} / {secondary_label}"

        if primary_label:
            return f"{primary_label} mix" if is_mixed else primary_label

        if secondary_label:
            return secondary_label

        return ""

    @staticmethod
    def species_label(value: str | None) -> str:
        return {
            "DOG": "Dog",
            "CAT": "Cat",
        }.get(str(value or "").upper(), PetTaxonomyPresentationService._enum_label(value))

    @staticmethod
    def age_label(value: str | None, *, species: str | None = None) -> str:
        normalized = str(value or "").upper()
        species_normalized = str(species or "").upper()
        if normalized == "BABY":
            return "Kitten" if species_normalized == "CAT" else "Puppy"
        return PetTaxonomyPresentationService._enum_label(value)

    @staticmethod
    def size_label(value: str | None) -> str:
        return {
            "S": "Small",
            "M": "Medium",
            "L": "Large",
            "XL": "Extra large",
        }.get(str(value or "").upper(), PetTaxonomyPresentationService._enum_label(value))

    @staticmethod
    def sex_label(value: str | None) -> str:
        return {
            "MALE": "Male",
            "FEMALE": "Female",
        }.get(str(value or "").upper(), PetTaxonomyPresentationService._enum_label(value))

    @classmethod
    def label_list(cls, values) -> list[str]:
        labels: list[str] = []
        seen = set()
        for value in values or []:
            label = cls._enum_label(FieldNormalizerService.normalize_short_text(str(value or "")))
            if not label:
                continue
            key = label.lower()
            if key in seen:
                continue
            seen.add(key)
            labels.append(label)
        return labels

    @staticmethod
    def _enum_label(value: str | None) -> str:
        return " ".join(part.capitalize() for part in str(value or "").replace("_", " ").lower().split())
