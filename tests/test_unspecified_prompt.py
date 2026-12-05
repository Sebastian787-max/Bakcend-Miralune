"""The writer must not comment on what the user did not specify."""

from app.integrations.prompts import SYSTEM_PROMPT_WRITE


def test_write_prompt_forbids_commenting_on_missing_criteria() -> None:
    prompt = " ".join(SYSTEM_PROMPT_WRITE.split())

    assert "PROHIBIDO comentar lo que el usuario NO especificó" in prompt
