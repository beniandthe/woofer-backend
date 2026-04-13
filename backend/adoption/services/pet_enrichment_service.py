import re
from typing import Iterable, Optional

from adoption.services.description_sanitizer_service import DescriptionSanitizerService
from adoption.services.provider_content_separation_service import ProviderContentSeparationService


DEFAULT_FUN_TAGLINES = [
    "Ready to meet a new sidekick.",
    "Looking for a cozy home base.",
    "Here for good vibes and belly rubs (if offered).",
]


def _stable_tagline(seed: str) -> str:
    if not seed:
        return DEFAULT_FUN_TAGLINES[0]
    idx = sum(ord(c) for c in seed) % len(DEFAULT_FUN_TAGLINES)
    return DEFAULT_FUN_TAGLINES[idx]


class PetEnrichmentService:
    """
    Deterministic, provider agnostic enrichment.

    Produces:
      short, warm, neutral summary (1 to 2 sentences)
      ONLY uses info present in raw_description
      never blocks ingestion
    """

    MAX_LEN = 220

    @staticmethod
    def generate_fun_neutral_summary(raw_description: Optional[str]) -> Optional[str]:
        if not raw_description:
            return None

        pet_story_text = ProviderContentSeparationService.pet_story_text(raw_description)
        text = DescriptionSanitizerService.sanitize_description(pet_story_text or raw_description)
        if not text:
            return None

        text = re.sub(r"\s+", " ", text)
        text = re.sub(r"(?:\*+|_+|~+)", "", text).strip()
        lowered = text.lower()

        traits = []
        for kw, label in [
            ("gentle", "gentle"),
            ("sweet", "sweet"),
            ("friendly", "friendly"),
            ("playful", "playful"),
            ("calm", "calm"),
            ("snuggle", "snuggly"),
            ("cuddle", "snuggly"),
            ("goofy", "goofy"),
            ("curious", "curious"),
            ("shy", "a little shy"),
            ("quiet", "quiet"),
            ("energetic", "energetic"),
            ("active", "active"),
        ]:
            if kw in lowered and label not in traits:
                traits.append(label)

        compat = []
        if "kids" in lowered or "children" in lowered:
            if "good with" in lowered or "great with" in lowered:
                compat.append("may do well with kids")
        if "dog" in lowered and ("good with" in lowered or "gets along" in lowered):
            compat.append("may enjoy dog friends")
        if "cat" in lowered and ("good with" in lowered or "gets along" in lowered):
            compat.append("may do well with cats")

        if traits:
            top = traits[:3]
            trait_phrase = ", ".join(top[:-1]) + (f", and {top[-1]}" if len(top) > 1 else top[0])
            s1 = f"A {trait_phrase} pup."
        else:
            s1 = "A pup with their own vibe."

        if compat:
            s2 = f"They {compat[0]}."
        else:
            s2 = _stable_tagline(text)

        out = f"{s1} {s2}".strip()

        if len(out) > PetEnrichmentService.MAX_LEN:
            out = out[: PetEnrichmentService.MAX_LEN - 3].rstrip() + "..."

        return out

    @staticmethod
    def enrich_missing_ai_descriptions(pets: Iterable["Pet"]) -> int:
        """
        Deterministic. Non-blocking. Only fills blank/null ai_description.
        Returns count updated.
        """
        updated = 0
        max_enrich_per_ingest = 200
        pets = pets[:max_enrich_per_ingest]
        for pet in pets:
            try:
                if pet.ai_description and pet.ai_description.strip():
                    continue
                if not pet.raw_description or not pet.raw_description.strip():
                    continue

                gen = PetEnrichmentService.generate_fun_neutral_summary(pet.raw_description)
                if not gen:
                    continue

                pet.ai_description = gen
                pet.save(update_fields=["ai_description"])
                updated += 1
            except Exception:
                continue
        return updated
