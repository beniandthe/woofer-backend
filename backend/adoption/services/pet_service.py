from adoption.models import Pet

class PetService:
    @staticmethod
    def get_pet_detail(pet_id):
        # Keep organization + risk in one query so detail serialization stays query-free.
        return Pet.objects.publicly_visible().with_card_context().get(pet_id=pet_id)
