from __future__ import annotations

import json
from typing import Any

import requests
from django.conf import settings


class OpenAIPetEnrichmentError(Exception):
    pass


class OpenAIPetEnrichmentConfigurationError(OpenAIPetEnrichmentError):
    pass


class OpenAIPetEnrichmentRefusal(OpenAIPetEnrichmentError):
    pass


class OpenAIPetEnrichmentClient:
    SCHEMA_NAME = "woofer_pet_enrichment"

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str,
        reasoning_effort: str,
        use_env_proxy: bool = False,
        timeout: int = 45,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.reasoning_effort = reasoning_effort
        self.use_env_proxy = use_env_proxy
        self.timeout = timeout

    @classmethod
    def from_settings(cls) -> "OpenAIPetEnrichmentClient":
        api_key = getattr(settings, "OPENAI_API_KEY", "")
        if not api_key:
            raise OpenAIPetEnrichmentConfigurationError("OPENAI_API_KEY is not configured.")

        return cls(
            api_key=api_key,
            base_url=getattr(settings, "OPENAI_API_BASE_URL", "https://api.openai.com/v1"),
            model=getattr(settings, "WOOFER_AI_OPENAI_MODEL", "gpt-5.4-mini"),
            reasoning_effort=getattr(settings, "WOOFER_AI_OPENAI_REASONING_EFFORT", "low"),
            use_env_proxy=getattr(settings, "WOOFER_AI_OPENAI_USE_ENV_PROXY", False),
        )

    def generate_pet_enrichment(self, snapshot: dict[str, Any]) -> dict[str, Any]:
        payload = {
            "model": self.model,
            "input": [
                {
                    "role": "system",
                    "content": (
                        "You create grounded adopter-facing pet summaries for Woofer. "
                        "Use only the provided pet facts and pet description. "
                        "Do not invent behavior, health details, or compatibility claims. "
                        "Write both outputs in first person as if the pet is introducing themselves. "
                        "Keep the writing warm, concise, empathetic, and factual. "
                        "The summary should be two to four short sentences that would feel natural on a mobile feed card. "
                        "The detail story should feel fuller and more personal for a pet detail page, ideally two short paragraphs. "
                        "Do not repeat the exact same sentence structure between the summary and the detail story. "
                        "Fit signals must be short and should reflect either a strength, a consideration, "
                        "or something the adopter should ask the rescue."
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(snapshot, ensure_ascii=True),
                },
            ],
            "reasoning": {"effort": self.reasoning_effort},
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": self.SCHEMA_NAME,
                    "schema": self._response_schema(),
                    "strict": True,
                }
            },
        }

        session = requests.Session()
        session.trust_env = self.use_env_proxy

        response = session.post(
            f"{self.base_url}/responses",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=self.timeout,
        )
        try:
            data = response.json()
        except ValueError as exc:
            raise OpenAIPetEnrichmentError("OpenAI returned a non-JSON response.") from exc

        if response.status_code >= 400:
            raise OpenAIPetEnrichmentError(
                f"OpenAI request failed with status {response.status_code}: {data}"
            )

        output_text = self._extract_output_text(data)
        try:
            parsed = json.loads(output_text)
        except json.JSONDecodeError as exc:
            raise OpenAIPetEnrichmentError("OpenAI enrichment output was not valid JSON.") from exc

        parsed["_raw_response"] = data
        return parsed

    @staticmethod
    def _response_schema() -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "summary": {
                    "type": "string",
                    "description": "A concise, first-person summary grounded in the provided pet facts.",
                },
                "detail_story": {
                    "type": "string",
                    "description": "A fuller first-person pet detail story grounded in the provided pet facts.",
                },
                "fit_signals": {
                    "type": "array",
                    "description": "Short grounded fit signals for decision support.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "label": {
                                "type": "string",
                                "description": "A short human-readable fit signal label.",
                            },
                            "kind": {
                                "type": "string",
                                "enum": ["strength", "consideration", "ask_rescue"],
                                "description": "Whether the signal is a strength, a consideration, or a rescue follow-up.",
                            },
                        },
                        "required": ["label", "kind"],
                        "additionalProperties": False,
                    },
                },
            },
            "required": ["summary", "detail_story", "fit_signals"],
            "additionalProperties": False,
        }

    @classmethod
    def _extract_output_text(cls, data: dict[str, Any]) -> str:
        output_text = data.get("output_text")
        if isinstance(output_text, str) and output_text.strip():
            return output_text

        for item in data.get("output", []) or []:
            for content in item.get("content", []) or []:
                refusal = content.get("refusal")
                if isinstance(refusal, str) and refusal.strip():
                    raise OpenAIPetEnrichmentRefusal(refusal)

                text = content.get("text")
                if isinstance(text, str) and text.strip():
                    return text

        raise OpenAIPetEnrichmentError("OpenAI response did not include parseable output text.")
