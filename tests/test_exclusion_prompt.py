"""The interpretation prompt must not turn exclusions into search themes."""

from app.integrations.prompts import SYSTEM_PROMPT_INTERPRET


def test_interpret_prompt_forbids_excluded_genres_as_themes() -> None:
    prompt = " ".join(SYSTEM_PROMPT_INTERPRET.split())

    assert "PROHIBIDO convertir un género excluido en tema de búsqueda" in prompt
    assert "ni con otra palabra, traducción o sinónimo" in prompt
