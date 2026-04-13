from adoption.models import Application


class ApplicationJourneyService:
    @staticmethod
    def build(application: Application) -> dict:
        pet = application.pet
        organization = application.organization
        apply_url = getattr(pet, "apply_url", "") or ""
        apply_hint = getattr(pet, "apply_hint", "") or ""
        organization_name = organization.name or "the rescue"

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
                        "title": "Watch for follow-up questions",
                        "body": "Keep an eye on your email and voicemail in case the rescue reaches out quickly.",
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
                "they will reach out directly."
            ),
            "primary_action": None,
            "checklist": [
                {
                    "title": "Watch for outreach",
                    "body": "Check email and voicemail for next steps from the rescue.",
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
