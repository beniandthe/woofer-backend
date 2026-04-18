from __future__ import annotations

from typing import Iterable
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


IGNORED_DEDUPE_QUERY_PARAMS = {"w", "width", "h", "height"}


class MediaHygieneService:
    DEFAULT_SHORTLIST_LIMIT = 3

    @classmethod
    def clean_photo_urls(cls, urls: Iterable[str] | None) -> list[str]:
        cleaned: list[str] = []
        seen = set()

        for value in urls or []:
            if not isinstance(value, str):
                continue

            url = cls._clean_url(value)
            if not url:
                continue

            key = cls._dedupe_key(url)
            if key in seen:
                continue

            seen.add(key)
            cleaned.append(url)

        return cleaned

    @classmethod
    def shortlist_candidate_photo_urls(
        cls,
        urls: Iterable[str] | None,
        *,
        limit: int | None = None,
    ) -> list[str]:
        cleaned = cls.clean_photo_urls(urls)
        if limit is None:
            limit = cls.DEFAULT_SHORTLIST_LIMIT
        return cleaned[: max(0, int(limit))]

    @staticmethod
    def _clean_url(value: str) -> str:
        url = str(value or "").strip()
        if not url:
            return ""

        try:
            parts = urlsplit(url)
        except Exception:
            return url

        if not parts.scheme or not parts.netloc:
            return url

        query = urlencode(sorted(parse_qsl(parts.query, keep_blank_values=True)), doseq=True)
        return urlunsplit(
            (
                parts.scheme.lower(),
                parts.netloc.lower(),
                parts.path,
                query,
                "",
            )
        )

    @classmethod
    def _dedupe_key(cls, url: str) -> str:
        try:
            parts = urlsplit(url)
        except Exception:
            return url.lower()

        if not parts.scheme or not parts.netloc:
            return url.lower()

        filtered_query = [
            (key, value)
            for key, value in parse_qsl(parts.query, keep_blank_values=True)
            if key.lower() not in IGNORED_DEDUPE_QUERY_PARAMS
        ]
        normalized_query = urlencode(sorted(filtered_query), doseq=True)
        return urlunsplit(
            (
                parts.scheme.lower(),
                parts.netloc.lower(),
                parts.path,
                normalized_query,
                "",
            )
        )
