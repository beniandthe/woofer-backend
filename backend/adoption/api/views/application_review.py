from django.http import HttpResponse
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from adoption.services.application_review_service import ApplicationReviewService


class ApplicationReviewActionView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, application_id, action):
        application = ApplicationReviewService.mark_review(
            application_id=application_id,
            action=action,
        )
        status_label = application.organization_review_status.replace("_", " ").title()
        pet_name = application.pet.name
        body = (
            "<html><body style=\"font-family: sans-serif; padding: 32px; background: #fff; color: #17365d;\">"
            f"<h1 style=\"margin-bottom: 12px;\">Woofer confirmation saved</h1>"
            f"<p style=\"font-size: 16px; line-height: 1.5;\">"
            f"You marked the application for <strong>{pet_name}</strong> as <strong>{status_label}</strong>."
            "</p>"
            "<p style=\"font-size: 14px; line-height: 1.5; color: #44566f;\">"
            "Woofer will reflect that update back to the adopter in their application tracker."
            "</p>"
            "</body></html>"
        )
        return HttpResponse(body)
