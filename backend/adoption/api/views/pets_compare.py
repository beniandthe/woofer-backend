from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from adoption.api.serializers.pets_compare import PetCompareItemSerializer
from adoption.services.pet_compare_service import PetCompareService


class PetsCompareView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        pet_ids = PetCompareService.normalize_pet_ids(request.query_params.getlist("pet_id"))

        if len(pet_ids) < PetCompareService.MIN_COMPARE_PETS:
            raise ValidationError(
                {
                    "pet_id": (
                        f"Provide at least {PetCompareService.MIN_COMPARE_PETS} pet_id values to compare."
                    )
                }
            )

        if len(pet_ids) > PetCompareService.MAX_COMPARE_PETS:
            raise ValidationError(
                {
                    "pet_id": (
                        f"Compare supports at most {PetCompareService.MAX_COMPARE_PETS} pets at once."
                    )
                }
            )

        pets = PetCompareService.get_compare_pets(pet_ids)
        if len(pets) != len(pet_ids):
            found_ids = {str(pet.pet_id) for pet in pets}
            missing = [pet_id for pet_id in pet_ids if pet_id not in found_ids]
            raise ValidationError({"pet_id": f"Unknown pet_id values: {', '.join(missing)}"})

        return Response(
            {
                "count": len(pets),
                "items": PetCompareItemSerializer(pets, many=True).data,
            }
        )
