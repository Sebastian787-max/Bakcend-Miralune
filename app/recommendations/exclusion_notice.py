"""Server-written statements about excluded genres."""

from collections.abc import Sequence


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
