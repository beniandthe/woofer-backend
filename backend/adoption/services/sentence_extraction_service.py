from __future__ import annotations

import re


PROTECTED_PERIOD = "__WOOFER_DOT__"
PROTECTED_ABBREVIATIONS_RE = re.compile(
    r"\b(?:Mr|Mrs|Ms|Dr|St|Sr|Jr|Prof|Rev)\.|\b(?:[A-Za-z]\.){2,}",
    re.IGNORECASE,
)


class SentenceExtractionService:
    @classmethod
    def first_sentence(cls, paragraph: str) -> str:
        normalized = (paragraph or "").strip()
        if not normalized:
            return ""

        protected = PROTECTED_ABBREVIATIONS_RE.sub(
            lambda match: match.group(0).replace(".", PROTECTED_PERIOD),
            normalized,
        )
        parts = re.split(r"(?<=[.!?])\s+", protected, maxsplit=1)
        sentence = parts[0] if parts else protected
        return sentence.replace(PROTECTED_PERIOD, ".").strip()
