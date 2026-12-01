"""Translate user genre wording to provider genre names."""

from collections.abc import Iterable

from .normalization import normalize_text

GENRE_ALIASES: dict[str, tuple[str, ...]] = {
    "accion": ("Action & Adventure",),
    "accion o aventuras": ("Action & Adventure",),
    "action": ("Action & Adventure",),
    "aventura": ("Action & Adventure",),
    "aventuras": ("Action & Adventure",),
    "animacion": ("Animación",),
    "animation": ("Animación",),
    "belico": ("War & Politics",),
    "ciencia ficcion": ("Sci-Fi & Fantasy",),
    "ciencia ficcion o fantasia": ("Sci-Fi & Fantasy",),
    "comedia": ("Comedia",),
    "comedy": ("Comedia",),
    "crimen": ("Crimen",),
    "criminal": ("Crimen",),
    "delitos": ("Crimen",),
    "documental": ("Documental",),
    "documentary": ("Documental",),
    "drama": ("Drama",),
    "familia": ("Familia",),
    "familiar": ("Familia",),
    "fantasia": ("Sci-Fi & Fantasy",),
    "fantasy": ("Sci-Fi & Fantasy",),
    "infantil": ("Kids",),
    "intriga": ("Misterio",),
    "kids": ("Kids",),
    "misterio": ("Misterio",),
    "mystery": ("Misterio",),
    "ninos": ("Kids",),
    "politica": ("War & Politics",),
    "politico": ("War & Politics",),
    "sci fi": ("Sci-Fi & Fantasy",),
    "science fiction": ("Sci-Fi & Fantasy",),
    "suspenso": ("Misterio",),
    "telenovela": ("Soap",),
    "thriller": ("Misterio",),
    "vaqueros": ("Western",),
    "western": ("Western",),
}

DIRECT_GENRES = {
    "Action & Adventure",
    "Animación",
    "Comedia",
    "Crimen",
    "Documental",
    "Drama",
    "Familia",
    "Kids",
    "Misterio",
    "News",
    "Reality",
    "Sci-Fi & Fantasy",
    "Soap",
    "Talk",
    "War & Politics",
    "Western",
}

CRIME_HINTS = {"crimen", "criminal", "delito", "delitos"}


def translate_user_genres(
    values: Iterable[str],
    available_genres: Iterable[str],
    *,
    context: str = "",
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Resolve user wording to exact provider genres and unresolved themes."""
    available = set(available_genres)
    direct_by_name = {normalize_text(genre): genre for genre in available}
    translated: list[str] = []
    themes: list[str] = []

    for value in values:
        cleaned = value.strip()
        if not cleaned:
            continue
        normalized = normalize_text(cleaned)
        candidates = direct_by_name.get(normalized)
        if candidates is not None:
            translated.append(candidates)
            continue

        aliases = GENRE_ALIASES.get(normalized, ())
        resolved = [
            canonical
            for canonical in aliases
            if canonical in available
        ]
        if resolved:
            translated.extend(resolved)
            continue
        themes.append(cleaned)

    normalized_context = set(normalize_text(context).split())
    if (
        "Misterio" in available
        and "Misterio" in translated
        and "Crimen" in available
        and normalized_context & CRIME_HINTS
    ):
        translated.append("Crimen")

    return _unique(translated), _unique(themes)


def _unique(values: list[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(values))
