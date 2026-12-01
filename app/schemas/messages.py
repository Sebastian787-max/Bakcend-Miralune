"""Conversation message exchange models."""

from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator

from .base import ContractModel
from .limits import MESSAGE_MAX_LENGTH, MESSAGE_MIN_LENGTH


class Message(ContractModel):
    """A user or assistant message in limited conversation context."""

    role: Literal["user", "assistant"]
    content: str = Field(
        strict=True,
        min_length=MESSAGE_MIN_LENGTH,
        max_length=MESSAGE_MAX_LENGTH,
    )
    created_at: datetime | None = None

    @field_validator("content", mode="before")
    @classmethod
    def strip_content(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value
