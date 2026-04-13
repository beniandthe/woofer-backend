from __future__ import annotations

import re
from typing import Any, Iterable, Optional

from adoption.services.description_sanitizer_service import DescriptionSanitizerService


LOW_SIGNAL_SENTENCE_PATTERNS = [
    re.compile(r"click here to sponsor", re.IGNORECASE),
    re.compile(r"if you are interested\b", re.IGNORECASE),
    re.compile(r"please contact\b", re.IGNORECASE),
    re.compile(r"contact[:\s]", re.IGNORECASE),
    re.compile(r"watch the video", re.IGNORECASE),
    re.compile(r"put in an application", re.IGNORECASE),
    re.compile(r"submit an application", re.IGNORECASE),
    re.compile(r"apply today", re.IGNORECASE),
]

SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
WORD_RE = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")


class FieldNormalizerService:
    BREED_EXACT_ALIASES = {
        "australian cattle dog / blue heeler": "Australian Cattle Dog / Blue Heeler",
        "australian cattle dog/blue heeler": "Australian Cattle Dog / Blue Heeler",
    }

    @classmethod
    def normalize_pet_payload(cls, pet: dict[str, Any]) -> dict[str, Any]:
        normalized = dict(pet or {})
        normalized["name"] = cls.normalize_name(normalized.get("name") or "Unknown") or "Unknown"
        normalized["breed_primary"] = cls.normalize_breed_name(normalized.get("breed_primary"))
        normalized["breed_secondary"] = cls.normalize_breed_name(normalized.get("breed_secondary"))
        normalized["raw_description"] = cls.normalize_long_text(normalized.get("raw_description"))
        normalized["ai_description"] = cls.normalize_short_text(normalized.get("ai_description")) or None
        normalized["apply_hint"] = cls.normalize_short_text(normalized.get("apply_hint")) or ""
        normalized["adoption_fee"] = cls.normalize_adoption_fee(normalized.get("adoption_fee")) or ""
        normalized["adoption_requirements"] = cls.normalize_requirement_items(
            normalized.get("adoption_requirements") or []
        )
        return normalized

    @classmethod
    def normalize_organization_payload(cls, org: dict[str, Any]) -> dict[str, Any]:
        normalized = dict(org or {})
        normalized["name"] = cls.normalize_short_text(normalized.get("name")) or "Unknown Organization"
        normalized["location"] = cls.normalize_short_text(normalized.get("location")) or "Unknown"
        normalized["adoption_process"] = cls.normalize_long_text(
            normalized.get("adoption_process"),
            strip_low_signal=False,
        )
        normalized["meet_pets"] = cls.normalize_long_text(
            normalized.get("meet_pets"),
            strip_low_signal=False,
        )
        normalized["adoption_url"] = cls.normalize_short_text(normalized.get("adoption_url")) or ""
        return normalized

    @staticmethod
    def normalize_short_text(value: Optional[str]) -> str:
        text = DescriptionSanitizerService.sanitize_description(value or "")
        text = re.sub(r"\s+", " ", text).strip(" \n\t-")
        return text

    @classmethod
    def normalize_name(cls, value: Optional[str]) -> str:
        text = cls.normalize_short_text(value)
        if not text:
            return ""
        if cls._needs_case_normalization(text):
            return cls._smart_title_case(text)
        return text

    @classmethod
    def normalize_breed_name(cls, value: Optional[str]) -> Optional[str]:
        text = cls.normalize_short_text(value)
        if not text:
            return None
        text = re.sub(r"\s*/\s*", " / ", text)
        text = re.sub(r"\s+", " ", text).strip()
        alias = cls.BREED_EXACT_ALIASES.get(text.lower())
        if alias:
            return alias
        return cls._smart_title_case(text)

    @classmethod
    def normalize_adoption_fee(cls, value: Optional[str]) -> str:
        text = cls.normalize_short_text(value)
        if not text:
            return ""

        amount_match = re.fullmatch(r"\$?\s*(\d+)(?:\.00)?", text)
        if amount_match:
            return f"${amount_match.group(1)}"

        lowered = text.lower()
        if lowered in {"waived", "fee waived", "adoption fee waived", "no fee"}:
            return "Fee waived"
        if lowered in {"call for fee", "contact for fee"}:
            return "Contact rescue for fee"

        return text

    @classmethod
    def normalize_requirement_items(cls, items: Iterable[Any]) -> list[str]:
        normalized: list[str] = []
        seen = set()
        for item in items:
            text = cls.normalize_short_text(str(item or ""))
            if not text:
                continue
            text = cls._sentence_case(text) if cls._needs_case_normalization(text) else text
            lowered = text.lower()
            if lowered in seen:
                continue
            seen.add(lowered)
            normalized.append(text)
        return normalized

    @classmethod
    def normalize_long_text(cls, value: Optional[str], *, strip_low_signal: bool = True) -> str:
        paragraphs = cls.paragraphs_from_text(value, strip_low_signal=strip_low_signal)
        return "\n\n".join(paragraphs)

    @classmethod
    def paragraphs_from_text(cls, value: Optional[str], *, strip_low_signal: bool = True) -> list[str]:
        text = DescriptionSanitizerService.sanitize_description(value or "")
        if not text:
            return []

        text = re.sub(r"\n(?=[A-Z][A-Za-z&' -]{1,40}:)", "\n\n", text)
        text = re.sub(r"(?m)^([^\n.!?]{1,60})\n(?=[A-Z])", r"\1\n\n", text)
        text = re.sub(r"(?<=[.!?])\s+(?=[A-Z][A-Za-z&' -]{1,40}:)", "\n\n", text)

        raw_paragraphs = [part.strip() for part in re.split(r"\n{2,}", text) if part.strip()]
        paragraphs: list[str] = []
        seen = set()

        for raw_paragraph in raw_paragraphs:
            paragraph = cls._normalize_spacing(raw_paragraph)
            if strip_low_signal:
                paragraph = cls._strip_low_signal_sentences(paragraph)
            paragraph = cls._normalize_spacing(paragraph)
            if not paragraph:
                continue
            lowered = paragraph.lower()
            if lowered in seen:
                continue
            seen.add(lowered)
            paragraphs.append(paragraph)

        return paragraphs

    @classmethod
    def _strip_low_signal_sentences(cls, paragraph: str) -> str:
        sentences = SENTENCE_SPLIT_RE.split(paragraph.strip())
        kept: list[str] = []
        for sentence in sentences:
            cleaned = cls._normalize_spacing(sentence)
            if not cleaned:
                continue
            if cls._is_low_signal_sentence(cleaned):
                continue
            kept.append(cleaned)
        return " ".join(kept).strip()

    @staticmethod
    def _is_low_signal_sentence(sentence: str) -> bool:
        lowered = sentence.lower().strip()
        if any(pattern.search(lowered) for pattern in LOW_SIGNAL_SENTENCE_PATTERNS):
            return True
        if "@" in lowered and ("contact" in lowered or "email" in lowered):
            return True
        return False

    @staticmethod
    def _normalize_spacing(text: str) -> str:
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\s+([,.;:!?])", r"\1", text)
        return text.strip()

    @staticmethod
    def _needs_case_normalization(text: str) -> bool:
        letters = [char for char in text if char.isalpha()]
        if not letters:
            return False
        upper_ratio = sum(1 for char in letters if char.isupper()) / len(letters)
        lower_ratio = sum(1 for char in letters if char.islower()) / len(letters)
        return upper_ratio >= 0.8 or lower_ratio >= 0.95

    @classmethod
    def _smart_title_case(cls, text: str) -> str:
        return WORD_RE.sub(lambda match: cls._title_case_word(match.group(0)), text)

    @classmethod
    def _sentence_case(cls, text: str) -> str:
        lowered = WORD_RE.sub(lambda match: cls._lower_case_word(match.group(0)), text)
        for index, char in enumerate(lowered):
            if char.isalpha():
                return lowered[:index] + char.upper() + lowered[index + 1 :]
        return lowered

    @staticmethod
    def _title_case_word(word: str) -> str:
        if len(word) <= 3 and word.isupper():
            return word
        if word.isupper() or word.islower():
            parts = word.split("'")
            return "'".join(part[:1].upper() + part[1:].lower() if part else "" for part in parts)
        return word

    @staticmethod
    def _lower_case_word(word: str) -> str:
        if len(word) <= 3 and word.isupper():
            return word
        if word.isupper() or word.islower():
            return word.lower()
        return word
