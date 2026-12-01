"""Text normalization shared by pure recommendation rules."""

import re
import unicodedata


def normalize_text(value: str) -> str:
    """Normalize case, whitespace, accents, and punctuation."""
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    without_accents = "".join(
        character
        for character in decomposed
        if not unicodedata.combining(character)
    )
    return " ".join(re.findall(r"\w+", without_accents, flags=re.UNICODE))


def normalize_genres(values: list[str] | tuple[str, ...]) -> set[str]:
    """Return normalized non-empty genre names."""
    aliases = {
        "accion": "action adventure",
        "aventura": "action adventure",
        "aventuras": "action adventure",
        "belico": "war politics",
        "ciencia ficcion": "sci fi fantasy",
        "fantasia": "sci fi fantasy",
        "infantil": "kids",
        "intriga": "mystery",
        "misterio": "mystery",
        "politica": "war politics",
        "suspenso": "mystery",
        "telenovela": "soap",
        "vaqueros": "western",
    }
    return {
        aliases.get(normalized, normalized)
        for value in values
        if (normalized := normalize_text(value))
    }
