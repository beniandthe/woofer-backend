from django.db import transaction, IntegrityError
from adoption.models import Interest, Pet
from adoption.services.notification_service import NotificationService


class InterestService:
    @staticmethod
    def create_interest(user, pet_id):
        """
        Idempotent 'like':
        - If Interest exists, return it.
        - Otherwise create it.
        """
        # Ensure pet exists 404 handled by caller via get_object_or_404 or DoesNotExist
        pet = Pet.objects.publicly_visible().get(pet_id=pet_id)

        try:
            with transaction.atomic():
                interest = Interest.objects.create(user=user, pet=pet)
                created = True
                # Non blocking notification
                NotificationService.notify_interest_created(interest)
                return interest, created
        except IntegrityError:
            # Uniqueness constraint (user, pet) ensures dedupe
            return Interest.objects.select_related("pet").get(user=user, pet=pet), False

    @staticmethod
    def list_interests(user):
        return Interest.objects.for_user_list(user)

    @staticmethod
    def remove_interest(user, pet_id):
        deleted, _ = Interest.objects.filter(user=user, pet_id=pet_id).delete()
        return deleted > 0

    @staticmethod
    def get_interest_map(user, pet_ids):
        if not pet_ids:
            return {}

        return {
            str(pet_id): notification_status
            for pet_id, notification_status in Interest.objects.filter(
                user=user,
                pet_id__in=pet_ids,
            ).values_list("pet_id", "notification_status")
        }
