from django.test import SimpleTestCase

from adoption.services.pet_taxonomy_presentation_service import PetTaxonomyPresentationService


class _PetStub:
    def __init__(self, **kwargs):
        self.species = kwargs.get("species", "DOG")
        self.age_group = kwargs.get("age_group", "ADULT")
        self.size = kwargs.get("size", "M")
        self.sex = kwargs.get("sex", "MALE")
        self.breed_primary = kwargs.get("breed_primary", "AUSTRALIAN CATTLE DOG/BLUE HEELER")
        self.breed_secondary = kwargs.get("breed_secondary", "")
        self.is_mixed = kwargs.get("is_mixed", False)
        self.temperament_tags = kwargs.get("temperament_tags", ["VERY_GENTLE"])
        self.special_needs_flags = kwargs.get("special_needs_flags", ["MEDICAL_NEEDS"])


class PetTaxonomyPresentationServiceTests(SimpleTestCase):
    def test_build_for_pet_humanizes_core_pet_labels(self):
        display = PetTaxonomyPresentationService.build_for_pet(_PetStub())

        self.assertEqual(display["species_label"], "Dog")
        self.assertEqual(display["age_label"], "Adult")
        self.assertEqual(display["size_label"], "Medium")
        self.assertEqual(display["sex_label"], "Male")
        self.assertEqual(display["breed_label"], "Australian Cattle Dog / Blue Heeler")
        self.assertEqual(display["temperament_labels"], ["Very Gentle"])
        self.assertEqual(display["support_need_labels"], ["Medical Needs"])

    def test_age_label_uses_species_specific_baby_names(self):
        self.assertEqual(
            PetTaxonomyPresentationService.age_label("BABY", species="DOG"),
            "Puppy",
        )
        self.assertEqual(
            PetTaxonomyPresentationService.age_label("BABY", species="CAT"),
            "Kitten",
        )
