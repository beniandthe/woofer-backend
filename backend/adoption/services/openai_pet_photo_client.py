from __future__ import annotations

import json
from typing import Any

import requests
from django.conf import settings


class OpenAIPetPhotoError(Exception):
    pass


class OpenAIPetPhotoConfigurationError(OpenAIPetPhotoError):
    pass


class OpenAIPetPhotoRefusal(OpenAIPetPhotoError):
    pass


class OpenAIPetPhotoClient:
    SCHEMA_NAME = "woofer_pet_photo_intelligence"
    QUALITY_FLAGS = [
        "duplicate_photo",
        "logo_heavy",
        "text_heavy",
        "low_pet_visibility",
        "org_promo",
        "unclear_subject",
        "collage_layout",
        "non_pet_photo",
    ]

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str,
        reasoning_effort: str,
        use_env_proxy: bool = False,
        timeout: int = 60,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.reasoning_effort = reasoning_effort
        self.use_env_proxy = use_env_proxy
        self.timeout = timeout

    @classmethod
    def from_settings(cls) -> "OpenAIPetPhotoClient":
        api_key = getattr(settings, "OPENAI_API_KEY", "")
        if not api_key:
            raise OpenAIPetPhotoConfigurationError("OPENAI_API_KEY is not configured.")

        return cls(
            api_key=api_key,
            base_url=getattr(settings, "OPENAI_API_BASE_URL", "https://api.openai.com/v1"),
            model=getattr(settings, "WOOFER_AI_OPENAI_PHOTO_MODEL", "gpt-5.4-mini"),
            reasoning_effort=getattr(settings, "WOOFER_AI_OPENAI_PHOTO_REASONING_EFFORT", "low"),
            use_env_proxy=getattr(settings, "WOOFER_AI_OPENAI_USE_ENV_PROXY", False),
        )

    def generate_photo_intelligence(self, snapshot: dict[str, Any]) -> dict[str, Any]:
        payload = {
            "model": self.model,
            "input": [
                {
                    "role": "system",
                    "content": [
                        {
                            "type": "input_text",
                            "text": (
                                "You review adoptable pet photos for Woofer. "
                                "Use only what is visibly present in the provided images plus the small pet facts provided. "
                                "Do not invent health, behavior, breed certainty, or environment details. "
                                "Write short captions grounded in the visible image. "
                                "Return indices that match the photo order exactly, starting at 0. "
                                "Use quality flags only when the concern is visually clear."
                            ),
                        }
                    ],
                },
                {
                    "role": "user",
                    "content": self._build_user_content(snapshot),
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
            raise OpenAIPetPhotoError("OpenAI returned a non-JSON response.") from exc

        if response.status_code >= 400:
            raise OpenAIPetPhotoError(
                f"OpenAI request failed with status {response.status_code}: {data}"
            )

        output_text = self._extract_output_text(data)
        try:
            parsed = json.loads(output_text)
        except json.JSONDecodeError as exc:
            raise OpenAIPetPhotoError("OpenAI photo output was not valid JSON.") from exc

        parsed["_raw_response"] = data
        return parsed

    @classmethod
    def _build_user_content(cls, snapshot: dict[str, Any]) -> list[dict[str, Any]]:
        photos = snapshot.get("photos") or []
        photo_indexes = [photo.get("index") for photo in photos if isinstance(photo, dict)]
        facts = {
            "pet_id": snapshot.get("pet_id"),
            "name": snapshot.get("name"),
            "species": snapshot.get("species"),
            "breed_primary": snapshot.get("breed_primary"),
            "breed_secondary": snapshot.get("breed_secondary"),
            "organization_name": snapshot.get("organization_name"),
            "photo_indexes": photo_indexes,
        }
        content: list[dict[str, Any]] = [
            {
                "type": "input_text",
                "text": (
                    "Pet facts and image order:\n"
                    f"{json.dumps(facts, ensure_ascii=True)}\n"
                    "Review each photo in order."
                ),
            }
        ]
        for photo in photos:
            url = str(photo.get("url") or "").strip()
            if not url:
                continue
            content.append(
                {
                    "type": "input_image",
                    "image_url": url,
                }
            )
        return content

    @classmethod
    def _response_schema(cls) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "recommended_cover_index": {
                    "type": ["integer", "null"],
                    "description": "The strongest lead photo index, or null if none stands out.",
                },
                "photo_reviews": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "index": {
                                "type": "integer",
                                "description": "The zero-based photo index matching the image order.",
                            },
                            "caption": {
                                "type": "string",
                                "description": "A short grounded caption describing what is visible.",
                            },
                            "quality_flags": {
                                "type": "array",
                                "items": {
                                    "type": "string",
                                    "enum": cls.QUALITY_FLAGS,
                                },
                                "description": "Any visually clear concerns with the image.",
                            },
                        },
                        "required": ["index", "caption", "quality_flags"],
                        "additionalProperties": False,
                    },
                },
            },
            "required": ["recommended_cover_index", "photo_reviews"],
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
                    raise OpenAIPetPhotoRefusal(refusal)

                text = content.get("text")
                if isinstance(text, str) and text.strip():
                    return text

        raise OpenAIPetPhotoError("OpenAI response did not include parseable output text.")
