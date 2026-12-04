"""Server-written statements about excluded genres, and the guard for them."""

import re
from collections.abc import Sequence

from .genre_translation import GENRE_ALIASES
from .normalization import normalize_text

SAFE_INTRODUCTION = "Estas son series que encajan con tu búsqueda."
# Matched against normalized text: lowercase, without accents or punctuation.
FILTER_TALK = (
    r"\bfiltr",
    r"\bexclu",
    r"\bno (se )?(\w+ ){0,2}aplic",
)


def safe_introduction(text: str, excluded: Sequence[str]) -> str:
    """Replace a provider message about filters or naming an excluded genre.

    Names are matched as whole words, ignoring case and accents, so "comedia" is
    not found inside "tragicomedia". Whatever the sentence claims, naming an
    excluded genre is enough to discard it.
    """
    normalized = normalize_text(text)
    patterns = list(FILTER_TALK)
    names = _genre_wordings(excluded)
    if names:
        alternatives = "|".join(re.escape(name) for name in names)
        patterns.append(rf"\b({alternatives})(s|es)?\b")
    if any(re.search(pattern, normalized) for pattern in patterns):
        return SAFE_INTRODUCTION
    return text


def _genre_wordings(excluded: Sequence[str]) -> list[str]:
    """Each excluded name plus the user wordings that translate to it."""
    names = {normalize_text(value) for value in excluded}
    names |= {
        alias
        for alias, canonical in GENRE_ALIASES.items()
        if any(genre in excluded for genre in canonical)
    }
    return sorted(name for name in names if name)


def exclusion_sentences(
    applied: Sequence[str],
    unapplied: Sequence[str],
) -> str:
    """State what was and was not excluded, from what the search really did."""
    sentences: list[str] = []
    if applied:
        sentences.append(f"Excluí: {', '.join(applied)}.")
    if unapplied:
        names = ", ".join(f"«{value}»" for value in unapplied)
        noun = "ese género" if len(unapplied) == 1 else "esos géneros"
        sentences.append(f"No pude filtrar {names} porque el catálogo no tiene {noun}.")
    return " ".join(sentences)
