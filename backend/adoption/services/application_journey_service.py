from adoption.models import Application


class ApplicationJourneyService:
    @staticmethod
    def _open_payment_request(application: Application):
        prefetched = getattr(application, "_prefetched_objects_cache", {}) or {}
        cached_requests = prefetched.get("payment_requests")
        if cached_requests is not None:
            active_statuses = {
                application.payment_requests.model.Status.OPEN,
                application.payment_requests.model.Status.FAILED,
            }
            candidates = [
                item
                for item in cached_requests
                if item.status in active_statuses
            ]
            candidates.sort(key=lambda item: item.created_at, reverse=True)
            return candidates[0] if candidates else None

        return (
            application.payment_requests.filter(
                status__in=[
                    application.payment_requests.model.Status.OPEN,
                    application.payment_requests.model.Status.FAILED,
                ]
            )
            .order_by("-created_at")
            .first()
        )

    @staticmethod
    def build(application: Application) -> dict:
        pet = application.pet
        organization = application.organization
        apply_url = getattr(pet, "apply_url", "") or ""
        apply_hint = getattr(pet, "apply_hint", "") or ""
        organization_name = organization.name or "the rescue"
        open_payment_request = ApplicationJourneyService._open_payment_request(application)

        if open_payment_request is not None:
            total = open_payment_request.total_cents / 100
            currency = (open_payment_request.currency or "usd").upper()
            return {
                "stage": "PAYMENT_REQUESTED",
                "tone": "action_required",
                "label": "Payment requested in Woofer",
                "summary": (
                    f"{organization_name} sent a payment request through Woofer for "
                    f"{currency} ${total:,.2f}. Open the application hub to review the note and pay securely."
                ),
                "primary_action": None,
                "checklist": [
                    {
                        "title": "Open the application hub",
                        "body": "Review the organization's message and the payment breakdown inside Woofer.",
                    },
                    {
                        "title": "Pay securely through Woofer",
                        "body": "Woofer routes the adoption amount to the organization and keeps its service fee separate.",
                    },
                ],
                "supporting_message": (
                    "Keeping payment requests in Woofer helps the rescue process stay traceable instead of splitting across email."
                ),
            }

        if application.email_status == Application.EmailStatus.FAILED:
            return {
                "stage": "FOLLOW_UP_DIRECTLY",
                "tone": "follow_up",
                "label": "Follow up directly",
                "summary": (
                    f"Woofer could not confirm a clean handoff to {organization_name}, "
                    "so the safest next step is to contact the rescue directly."
                ),
                "primary_action": (
                    {
                        "label": "Open the rescue application",
                        "href": apply_url,
                        "external": True,
                    }
                    if apply_url
                    else None
                ),
                "checklist": [
                    {
                        "title": "Reach out directly",
                        "body": (
                            apply_hint
                            or "Use the rescue's own application or contact path so your interest does not stall."
                        ),
                    },
                    {
                        "title": "Mention your Woofer request",
                        "body": "Tell the rescue you already submitted interest through Woofer so they can match records.",
                    },
                    {
                        "title": "Keep a few backup matches active",
                        "body": "A strong fit can take time, so it helps to keep momentum elsewhere while this gets sorted out.",
                    },
                ],
                "supporting_message": (
                    "Woofer is still tracking this application here so you do not lose the thread while you follow up."
                ),
            }

        if apply_url:
            return {
                "stage": "COMPLETE_RESCUE_FORM",
                "tone": "action_required",
                "label": "Finish the rescue's form",
                "summary": (
                    f"Woofer tracked your interest, and {organization_name} still needs its own application "
                    "before review can really begin."
                ),
                "primary_action": {
                    "label": "Continue with the rescue",
                    "href": apply_url,
                    "external": True,
                },
                "checklist": [
                    {
                        "title": "Complete the rescue's application",
                        "body": (
                            apply_hint
                            or "Most organizations need their own full form before they can review a potential match."
                        ),
                    },
                    {
                        "title": "Watch for Woofer updates",
                        "body": "If the rescue continues in Woofer, new notes and requests will stay attached to this application.",
                    },
                    {
                        "title": "Keep thoughtful backups active",
                        "body": "Great fits can move fast, so it is okay to keep a few other strong candidates in motion.",
                    },
                ],
                "supporting_message": (
                    "Woofer keeps this application in your history so you can pick back up without losing momentum."
                ),
            }

        return {
            "stage": "WAITING_ON_RESCUE",
            "tone": "waiting",
            "label": "Waiting on rescue review",
            "summary": (
                f"Your request is on file with {organization_name}. If they want to move forward, "
                "Woofer will keep the next steps here."
            ),
            "primary_action": None,
            "checklist": [
                {
                    "title": "Watch for Woofer updates",
                    "body": "Rescue status changes, notes, and payment requests can now stay attached to this application in Woofer.",
                },
                {
                    "title": "Revisit the pet's details",
                    "body": "Use the pet page to review fit notes, questions, and home expectations while you wait.",
                },
                {
                    "title": "Keep momentum up",
                    "body": "It is healthy to keep a few backup matches active while this application is being reviewed.",
                },
            ],
            "supporting_message": (
                "Woofer keeps this application visible so the process feels tracked instead of disappearing into a handoff."
            ),
        }
