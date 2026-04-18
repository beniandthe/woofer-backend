from django.contrib import admin
from django.test import TestCase

from adoption.admin import PetAIEnrichmentAdmin, PetAIEnrichmentInline, PetAdmin
from adoption.models import Pet, PetAIEnrichment


class AdminRegistrationTests(TestCase):
    def test_pet_admin_includes_ai_enrichment_inline(self):
        model_admin = admin.site._registry[Pet]

        self.assertIsInstance(model_admin, PetAdmin)
        inline_models = [inline.model for inline in model_admin.inlines]
        self.assertIn(PetAIEnrichment, inline_models)
        self.assertIn(PetAIEnrichmentInline.model, inline_models)

    def test_pet_ai_enrichment_model_is_registered(self):
        model_admin = admin.site._registry[PetAIEnrichment]

        self.assertIsInstance(model_admin, PetAIEnrichmentAdmin)

    def test_pet_admin_groups_ai_description_under_legacy_fallback_content(self):
        model_admin = admin.site._registry[Pet]

        fieldsets = model_admin.get_fieldsets(request=None)
        legacy_fieldset = next(
            (fieldset for fieldset in fieldsets if fieldset[0] == "Legacy fallback content"),
            None,
        )

        self.assertIsNotNone(legacy_fieldset)
        self.assertEqual(legacy_fieldset[1]["fields"], ("ai_description",))
