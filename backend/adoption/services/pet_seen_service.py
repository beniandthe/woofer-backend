from django.db import IntegrityError, transaction
from adoption.models import Pet, PetSeen


class PetSeenService:
    @staticmethod
    def mark_seen(user, pet_id, reason_code=None, reason_note=None):
        # Ensure pet exists
        pet = Pet.objects.publicly_visible().get(pet_id=pet_id)
        create_kwargs = {}
        if reason_code is not None:
            create_kwargs["reason_code"] = reason_code
        if reason_note is not None:
            create_kwargs["reason_note"] = reason_note

        try:
            with transaction.atomic():
                obj = PetSeen.objects.create(user=user, pet=pet, **create_kwargs)
                created = True
        except IntegrityError:
            obj = PetSeen.objects.get(user=user, pet=pet)
            created = False
            updates = []
            if reason_code is not None and obj.reason_code != reason_code:
                obj.reason_code = reason_code
                updates.append("reason_code")
            if reason_note is not None and obj.reason_note != reason_note:
                obj.reason_note = reason_note
                updates.append("reason_note")
            if updates:
                obj.save(update_fields=updates)

        return obj, created
