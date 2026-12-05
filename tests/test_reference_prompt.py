"""The writer must not compare anything it did not receive about a reference."""

from app.integrations.prompts import SYSTEM_PROMPT_WRITE


def test_write_prompt_forbids_comparing_reference_tone_or_plot() -> None:
    prompt = " ".join(SYSTEM_PROMPT_WRITE.split())

    assert "PROHIBIDO comparar el tono, el enfoque, la atmósfera o la trama" in prompt
    assert "solo recibes título y géneros" in prompt
