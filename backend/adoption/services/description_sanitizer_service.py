from __future__ import annotations

from html import unescape
import re
from typing import Optional


class DescriptionSanitizerService:
    _BREAK_TAG_RE = re.compile(r"(?i)<\s*br\s*/?\s*>")
    _PARAGRAPH_TAG_RE = re.compile(r"(?i)</?\s*(?:p|div|section|article|h[1-6])[^>]*>")
    _LIST_ITEM_OPEN_RE = re.compile(r"(?i)<\s*li[^>]*>")
    _LIST_ITEM_CLOSE_RE = re.compile(r"(?i)</\s*li\s*>")
    _TAG_RE = re.compile(r"<[^>]+>")
    _ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\u2060\ufeff]")
    _CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
    _MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
    _MULTI_SPACE_RE = re.compile(r"[ \t]{2,}")
    _SUSPICIOUS_MOJIBAKE_HINTS = ("Ã", "Â", "â€™", "â€œ", "â€", "â€“", "â€”", "â€¦")

    _TEXT_REPLACEMENTS = {
        "\r\n": "\n",
        "\r": "\n",
        "\u00a0": " ",
        "â€™": "'",
        "â€˜": "'",
        "â€œ": '"',
        "â€�": '"',
        "â€\x9c": '"',
        "â€\x9d": '"',
        'â€"': " - ",
        "â€“": " - ",
        "â€”": " - ",
        "â€¦": "...",
        "\x85": "...",
        "\x91": "'",
        "\x92": "'",
        "\x93": '"',
        "\x94": '"',
        "\x96": " - ",
        "\x97": " - ",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": " - ",
        "\u2014": " - ",
        "\u2026": "...",
        "\u2022": "- ",
        "\u2023": "- ",
        "\u25e6": "- ",
        "\u2043": "- ",
        "\u2212": "-",
        "\t": " ",
    }

    @classmethod
    def sanitize_description(cls, value: Optional[str]) -> str:
        if not value:
            return ""

        text = str(value)
        text = cls._maybe_fix_mojibake(text)
        text = unescape(text)
        text = cls._replace_text_tokens(text)
        text = cls._replace_block_markup(text)
        text = cls._ZERO_WIDTH_RE.sub("", text)
        text = cls._CONTROL_RE.sub("", text)
        text = cls._TAG_RE.sub(" ", text)
        text = unescape(text)
        text = cls._replace_text_tokens(text)
        text = cls._normalize_lines(text)
        return text.strip()

    @classmethod
    def normalize_for_analysis(cls, value: Optional[str]) -> str:
        text = cls.sanitize_description(value)
        text = text.lower()
        text = cls._MULTI_SPACE_RE.sub(" ", text)
        return text.strip()

    @classmethod
    def _replace_text_tokens(cls, text: str) -> str:
        for old, new in cls._TEXT_REPLACEMENTS.items():
            text = text.replace(old, new)
        return text

    @classmethod
    def _replace_block_markup(cls, text: str) -> str:
        text = cls._BREAK_TAG_RE.sub("\n", text)
        text = cls._PARAGRAPH_TAG_RE.sub("\n", text)
        text = cls._LIST_ITEM_OPEN_RE.sub("\n- ", text)
        text = cls._LIST_ITEM_CLOSE_RE.sub("", text)
        return text

    @classmethod
    def _normalize_lines(cls, text: str) -> str:
        normalized_lines = []
        for raw_line in text.split("\n"):
            line = cls._MULTI_SPACE_RE.sub(" ", raw_line).strip()
            if not line:
                normalized_lines.append("")
                continue
            if line.startswith("-") and not line.startswith("- "):
                line = "- " + line[1:].strip()
            normalized_lines.append(line)

        collapsed = "\n".join(normalized_lines)
        collapsed = cls._MULTI_NEWLINE_RE.sub("\n\n", collapsed)
        return collapsed.strip()

    @classmethod
    def _maybe_fix_mojibake(cls, text: str) -> str:
        if not any(marker in text for marker in cls._SUSPICIOUS_MOJIBAKE_HINTS):
            return text

        decode_candidate = cls._ZERO_WIDTH_RE.sub("", text)
        decode_candidate = cls._CONTROL_RE.sub("", decode_candidate)
        candidate = None
        for source_encoding in ("cp1252", "latin1"):
            try:
                candidate = decode_candidate.encode(source_encoding).decode("utf-8")
                break
            except (UnicodeEncodeError, UnicodeDecodeError):
                candidate = None

        if candidate is None:
            return text

        if candidate.count("\ufffd") > text.count("\ufffd"):
            return text
        return candidate
