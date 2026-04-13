from adoption.models import Pet


class PetCompareService:
    MIN_COMPARE_PETS = 2
    MAX_COMPARE_PETS = 4

    @staticmethod
    def normalize_pet_ids(pet_ids):
        normalized = []
        seen = set()
        for pet_id in pet_ids or []:
            candidate = str(pet_id).strip()
            if not candidate or candidate in seen:
                continue
            seen.add(candidate)
            normalized.append(candidate)
        return normalized

    @staticmethod
    def get_compare_pets(pet_ids):
        normalized = PetCompareService.normalize_pet_ids(pet_ids)
        pets = Pet.objects.publicly_visible().with_card_context().filter(pet_id__in=normalized)
        pets_by_id = {str(pet.pet_id): pet for pet in pets}
        return [pets_by_id[pet_id] for pet_id in normalized if pet_id in pets_by_id]
