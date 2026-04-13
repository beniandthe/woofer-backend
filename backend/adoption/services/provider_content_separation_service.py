from __future__ import annotations

import re
from dataclasses import dataclass

from adoption.services.field_normalizer_service import FieldNormalizerService


SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")

APPLICATION_PATTERNS = [
    re.compile(r"\badoption fee\b", re.IGNORECASE),
    re.compile(r"\bapply\b", re.IGNORECASE),
    re.compile(r"\bapplying\b", re.IGNORECASE),
    re.compile(r"\bapplication\b", re.IGNORECASE),
    re.compile(r"\badopt through\b", re.IGNORECASE),
    re.compile(r"\badopt out\b", re.IGNORECASE),
    re.compile(r"\badopter\b", re.IGNORECASE),
    re.compile(r"\bapproved adopter\b", re.IGNORECASE),
    re.compile(r"\bfirst come first served\b", re.IGNORECASE),
    re.compile(r"\bhome visit\b", re.IGNORECASE),
    re.compile(r"\bfit for your family\b", re.IGNORECASE),
    re.compile(r"\bplacing our animals appropriately\b", re.IGNORECASE),
    re.compile(r"\beligible for local adoption\b", re.IGNORECASE),
    re.compile(r"\blocal adoption only\b", re.IGNORECASE),
    re.compile(r"\bmeet(?:ing)?(?: the)? pet\b", re.IGNORECASE),
    re.compile(r"\bpre-?application\b", re.IGNORECASE),
    re.compile(r"\brefundable\b", re.IGNORECASE),
    re.compile(r"\btraining deposit\b", re.IGNORECASE),
    re.compile(r"\bvet history\b", re.IGNORECASE),
    re.compile(r"\bvaccinat", re.IGNORECASE),
    re.compile(r"\bmicro-?chip", re.IGNORECASE),
    re.compile(r"\bspayed\b", re.IGNORECASE),
    re.compile(r"\bneutered\b", re.IGNORECASE),
    re.compile(r"\bwelcome email\b", re.IGNORECASE),
    re.compile(r"\bwebsite\b", re.IGNORECASE),
    re.compile(r"\bwithin\b.+\bmile radius\b", re.IGNORECASE),
]

RESCUE_PROMO_PATTERNS = [
    re.compile(r"\bdog of the day\b", re.IGNORECASE),
    re.compile(r"\bfacebook\b", re.IGNORECASE),
    re.compile(r"\bhelp us promote\b", re.IGNORECASE),
    re.compile(r"\blike our\b", re.IGNORECASE),
    re.compile(r"\bshare (?:this post|this pet|with your friends|with friends and family)\b", re.IGNORECASE),
    re.compile(r"\bsponsor(?:ed)?\b", re.IGNORECASE),
    re.compile(r"\btell your friends\b", re.IGNORECASE),
]


@dataclass(frozen=True)
class SeparatedProviderContent:
    pet_paragraphs: list[str]
    application_paragraphs: list[str]
    rescue_paragraphs: list[str]


class ProviderContentSeparationService:
    @classmethod
    def separate_description(cls, value: str | None) -> SeparatedProviderContent:
        paragraphs = FieldNormalizerService.paragraphs_from_text(value or "", strip_low_signal=False)
        pet_paragraphs: list[str] = []
        application_paragraphs: list[str] = []
        rescue_paragraphs: list[str] = []

        for paragraph in paragraphs:
            classified = cls._split_and_classify(paragraph)
            pet_paragraphs.extend(classified["pet"])
            application_paragraphs.extend(classified["application"])
            rescue_paragraphs.extend(classified["rescue"])

        return SeparatedProviderContent(
            pet_paragraphs=cls._dedupe(pet_paragraphs),
            application_paragraphs=cls._dedupe(application_paragraphs),
            rescue_paragraphs=cls._dedupe(rescue_paragraphs),
        )

    @classmethod
    def pet_story_text(cls, value: str | None) -> str:
        separated = cls.separate_description(value)
        return "\n\n".join(separated.pet_paragraphs)

    @classmethod
    def _split_and_classify(cls, paragraph: str) -> dict[str, list[str]]:
        sentences = [part.strip() for part in SENTENCE_SPLIT_RE.split(paragraph.strip()) if part.strip()]
        if not sentences:
            return {"pet": [], "application": [], "rescue": []}

        buckets: dict[str, list[str]] = {"pet": [], "application": [], "rescue": []}
        current_category: str | None = None
        current_sentences: list[str] = []

        for sentence in sentences:
            category = cls._classify_sentence(sentence)
            if current_category is None:
                current_category = category
                current_sentences = [sentence]
                continue
            if category == current_category:
                current_sentences.append(sentence)
                continue
            buckets[current_category].append(" ".join(current_sentences).strip())
            current_category = category
            current_sentences = [sentence]

        if current_category and current_sentences:
            buckets[current_category].append(" ".join(current_sentences).strip())

        return buckets

    @classmethod
    def _classify_sentence(cls, sentence: str) -> str:
        if any(pattern.search(sentence) for pattern in RESCUE_PROMO_PATTERNS):
            return "rescue"
        if any(pattern.search(sentence) for pattern in APPLICATION_PATTERNS):
            return "application"
        return "pet"

    @staticmethod
    def _dedupe(values: list[str]) -> list[str]:
        deduped: list[str] = []
        seen = set()
        for value in values:
            key = value.lower().strip()
            if not key or key in seen:
                continue
            seen.add(key)
            deduped.append(value)
        return deduped
