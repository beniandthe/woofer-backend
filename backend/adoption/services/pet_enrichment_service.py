import re
from typing import Iterable, Optional

from adoption.services.description_sanitizer_service import DescriptionSanitizerService
from adoption.services.field_normalizer_service import FieldNormalizerService
from adoption.services.provider_content_separation_service import ProviderContentSeparationService
from adoption.services.sentence_extraction_service import SentenceExtractionService


DEFAULT_FUN_TAGLINES = [
    "I'd love to meet the right sidekick.",
    "I'm looking for a cozy home base.",
    "I'm here for good vibes and belly rubs, if offered.",
]

LEGACY_FUN_TAGLINES = [
    "Ready to meet a new sidekick.",
    "Looking for a cozy home base.",
    "Here for good vibes and belly rubs (if offered).",
]

GENERIC_FUN_TAGLINES = [*DEFAULT_FUN_TAGLINES, *LEGACY_FUN_TAGLINES]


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
            s1 = f"I'm {trait_phrase}."
        else:
            s1 = "I'm bringing my own kind of energy."

        if compat:
            s2 = f"I {compat[0]}."
        else:
            s2 = _stable_tagline(text)

        out = f"{s1} {s2}".strip()

        if len(out) > PetEnrichmentService.MAX_LEN:
            out = out[: PetEnrichmentService.MAX_LEN - 3].rstrip() + "..."

        return out

    @classmethod
    def generate_first_person_feed_summary(
        cls,
        raw_description: Optional[str],
        *,
        pet_name: Optional[str] = None,
        species: Optional[str] = None,
    ) -> Optional[str]:
        if not raw_description:
            return None

        pet_story_text = ProviderContentSeparationService.pet_story_text(raw_description)
        text = DescriptionSanitizerService.sanitize_description(pet_story_text or raw_description)
        if not text:
            return None

        paragraphs = FieldNormalizerService.paragraphs_from_text(text)
        if paragraphs:
            first_sentence = SentenceExtractionService.first_sentence(paragraphs[0]) or paragraphs[0]
            candidate = cls.to_first_person_summary(
                first_sentence,
                pet_name=pet_name,
                species=species,
            )
            if candidate:
                return candidate

        return cls.to_first_person_summary(text, pet_name=pet_name, species=species)

    @classmethod
    def to_first_person_summary(
        cls,
        text: Optional[str],
        *,
        pet_name: Optional[str] = None,
        species: Optional[str] = None,
    ) -> Optional[str]:
        normalized = FieldNormalizerService.normalize_short_text(text or "")
        if not normalized:
            return None

        candidate = cls._rewrite_to_first_person(normalized, pet_name=pet_name)
        if candidate:
            return cls._finalize_summary(candidate)

        fallback = cls.generate_fun_neutral_summary(normalized)
        if fallback:
            return cls._finalize_summary(fallback)

        species_label = "cat" if str(species or "").upper() == "CAT" else "pet"
        return cls._finalize_summary(
            f"My rescue has only shared a lighter profile so far, but I'm still a {species_label} worth getting to know."
        )

    @classmethod
    def _rewrite_to_first_person(cls, text: str, *, pet_name: Optional[str]) -> Optional[str]:
        candidate = text.strip()
        if not candidate:
            return None

        if cls._looks_first_person(candidate):
            return candidate

        subject_patterns = []
        if pet_name:
            subject_patterns.append(re.escape(pet_name.strip()))
        subject_patterns.extend([r"he", r"she", r"they"])
        subject_group = "|".join(p for p in subject_patterns if p)

        if subject_group:
            replacements = [
                (rf"^(?:{subject_group})\s+is\s+", "I'm "),
                (rf"^(?:{subject_group})\s+was\s+", "I was "),
                (rf"^(?:{subject_group})\s+has\s+", "I have "),
                (rf"^(?:{subject_group})\s+had\s+", "I had "),
                (rf"^(?:{subject_group})\s+can\s+", "I can "),
                (rf"^(?:{subject_group})\s+would\s+", "I would "),
                (rf"^(?:{subject_group})\s+needs\s+", "I need "),
                (rf"^(?:{subject_group})\s+need\s+", "I need "),
                (rf"^(?:{subject_group})\s+loves\s+", "I love "),
                (rf"^(?:{subject_group})\s+love\s+", "I love "),
                (rf"^(?:{subject_group})\s+likes\s+", "I like "),
                (rf"^(?:{subject_group})\s+like\s+", "I like "),
                (rf"^(?:{subject_group})\s+enjoys\s+", "I enjoy "),
                (rf"^(?:{subject_group})\s+enjoy\s+", "I enjoy "),
                (rf"^(?:{subject_group})\s+prefers\s+", "I prefer "),
                (rf"^(?:{subject_group})\s+prefer\s+", "I prefer "),
                (rf"^(?:{subject_group})\s+keeps\s+", "I keep "),
                (rf"^(?:{subject_group})\s+keep\s+", "I keep "),
                (rf"^(?:{subject_group})\s+settles\s+", "I settle "),
                (rf"^(?:{subject_group})\s+settle\s+", "I settle "),
                (rf"^(?:{subject_group})\s+relaxes\s+", "I relax "),
                (rf"^(?:{subject_group})\s+relax\s+", "I relax "),
                (rf"^(?:{subject_group})\s+walks\s+", "I walk "),
                (rf"^(?:{subject_group})\s+gets\s+", "I get "),
                (rf"^(?:{subject_group})\s+does\s+", "I do "),
            ]
            for pattern, replacement in replacements:
                rewritten = re.sub(pattern, replacement, candidate, count=1, flags=re.IGNORECASE)
                if rewritten != candidate:
                    return cls._normalize_first_person_conjugation(rewritten)

        leading_clause_rewrites = [
            (r"^loves\s+", "I love "),
            (r"^likes\s+", "I like "),
            (r"^enjoys\s+", "I enjoy "),
            (r"^prefers\s+", "I prefer "),
            (r"^needs\s+", "I need "),
            (r"^ready for\s+", "I'm ready for "),
            (r"^looking for\s+", "I'm looking for "),
            (r"^great with\s+", "I may do well with "),
            (r"^good with\s+", "I may do well with "),
            (r"^crate trained\b", "I'm crate trained"),
            (r"^potty trained\b", "I'm potty trained"),
            (r"^house trained\b", "I'm house trained"),
        ]
        for pattern, replacement in leading_clause_rewrites:
            rewritten = re.sub(pattern, replacement, candidate, count=1, flags=re.IGNORECASE)
            if rewritten != candidate:
                return cls._normalize_first_person_conjugation(rewritten)

        if re.match(r"^(gentle|sweet|friendly|playful|calm|quiet|curious|energetic|active|shy|goofy|snuggly|affectionate|loving)\b", candidate, re.IGNORECASE):
            return cls._normalize_first_person_conjugation(f"I'm {cls._lowercase_initial(candidate)}")

        return None

    @staticmethod
    def _looks_first_person(text: str) -> bool:
        return bool(re.match(r"^(?:I\b|I'm\b|I am\b|I've\b|I'd\b|My\b)", text, re.IGNORECASE))

    @staticmethod
    def _lowercase_initial(text: str) -> str:
        if not text:
            return text
        return text[:1].lower() + text[1:]

    @staticmethod
    def _normalize_first_person_conjugation(text: str) -> str:
        normalized = text
        rewrites = {
            "loves": "love",
            "likes": "like",
            "enjoys": "enjoy",
            "prefers": "prefer",
            "keeps": "keep",
            "settles": "settle",
            "relaxes": "relax",
            "needs": "need",
            "gets": "get",
        }
        for source, target in rewrites.items():
            normalized = re.sub(rf"(?i)\bI\s+{source}\b", f"I {target}", normalized)
            normalized = re.sub(rf"(?i)\band\s+{source}\b", f"and {target}", normalized)
        return normalized

    @classmethod
    def _finalize_summary(cls, summary: str) -> str:
        cleaned = FieldNormalizerService.normalize_short_text(summary)
        if not cleaned:
            return ""
        if cleaned[-1] not in ".!?":
            cleaned = f"{cleaned}."
        if len(cleaned) > cls.MAX_LEN:
            cleaned = cleaned[: cls.MAX_LEN - 3].rstrip() + "..."
        return cleaned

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
