from adoption.models import Pet
from adoption.services.field_normalizer_service import FieldNormalizerService
from adoption.services.provider_content_separation_service import ProviderContentSeparationService


class ApplicationProcessService:
    @staticmethod
    def build_for_pet(pet: Pet, organization=None) -> dict:
        organization = organization or pet.organization
        separated = ProviderContentSeparationService.separate_description(
            getattr(pet, "raw_description", "") or ""
        )
        process_source = FieldNormalizerService.normalize_long_text(
            getattr(organization, "adoption_process", "") or "",
            strip_low_signal=False,
        )
        meet_pets = FieldNormalizerService.normalize_long_text(
            getattr(organization, "meet_pets", "") or "",
            strip_low_signal=False,
        )
        provider_process_paragraphs = ApplicationProcessService._merge_paragraphs(
            FieldNormalizerService.paragraphs_from_text(
                process_source,
                strip_low_signal=False,
            ),
            separated.application_paragraphs,
        )
        process_paragraphs = (
            provider_process_paragraphs
            if provider_process_paragraphs
            else ApplicationProcessService._default_process_paragraphs(organization)
        )

        return {
            "fee": FieldNormalizerService.normalize_adoption_fee(
                getattr(pet, "adoption_fee", "") or ""
            ),
            "requirements": FieldNormalizerService.normalize_requirement_items(
                list(getattr(pet, "adoption_requirements", []) or [])
            ),
            "apply_url": (getattr(pet, "apply_url", "") or "").strip(),
            "apply_hint": FieldNormalizerService.normalize_short_text(
                getattr(pet, "apply_hint", "") or ""
            ),
            "adoption_url": (getattr(organization, "adoption_url", "") or "").strip(),
            "process_overview": "\n\n".join(process_paragraphs),
            "process_paragraphs": process_paragraphs,
            "has_provider_process": bool(provider_process_paragraphs),
            "meet_pets": meet_pets,
            "common_application_accepted": bool(
                getattr(organization, "is_common_application_accepted", False)
            ),
        }

    @staticmethod
    def _merge_paragraphs(*paragraph_lists: list[str]) -> list[str]:
        merged: list[str] = []
        seen = set()
        for paragraph_list in paragraph_lists:
            for paragraph in paragraph_list:
                key = (paragraph or "").strip().lower()
                if not key or key in seen:
                    continue
                seen.add(key)
                merged.append(paragraph)
        return merged

    @staticmethod
    def _default_process_paragraphs(organization) -> list[str]:
        org_name = FieldNormalizerService.normalize_short_text(
            getattr(organization, "name", "") or "the rescue"
        )
        return [
            f"Apply through Woofer to let {org_name} know you're interested.",
            "The rescue reviews fit and reaches out directly if they want to move forward.",
            "Woofer keeps the handoff in your application history so it is easy to pick back up.",
        ]
