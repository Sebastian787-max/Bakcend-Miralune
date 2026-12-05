"""Anthropic adapter for preference interpretation and narratives."""

import json
import re
from typing import Any

import anthropic
from anthropic import AsyncAnthropic
from pydantic import ValidationError

from app.core.errors import (
    InvalidProviderResponse,
    ProviderTimeout,
    ProviderUnavailable,
    RateLimited,
)
from app.core.settings import Settings
from app.recommendations.genre_translation import translate_user_genres
from app.recommendations.ranking import RankedSeries
from app.schemas import (
    Interpretation,
    InterpretationToolOutput,
    Message,
    Narrative,
    Preferences,
    Series,
)

from .prompts import (
    SYSTEM_PROMPT_INTERPRET,
    SYSTEM_PROMPT_WRITE,
    render_genre_equivalences,
)

INTERPRET_TOOL = "register_interpretation"
WRITE_TOOL = "register_narrative"


class ClaudeClient:
    """Use forced Anthropic tool calls for validated structured output."""

    def __init__(self, client: AsyncAnthropic, settings: Settings) -> None:
        self._client = client
        self._settings = settings

    async def interpret(
        self,
        message: str,
        context: list[Message],
        previous_preferences: Preferences | None,
        allowed_genres: list[str],
        min_year: int,
        max_year: int,
    ) -> Interpretation:
        system = SYSTEM_PROMPT_INTERPRET.format(
            min_year=min_year,
            max_year=max_year,
            allowed_genres=", ".join(allowed_genres),
            genre_equivalences=render_genre_equivalences(),
        )
        limited_context = (
            context[-self._settings.context_max_messages :]
            if self._settings.context_max_messages
            else []
        )
        prompt = "\n".join(
            [
                "<mensaje_usuario>",
                self._neutralize_close_tag(message, "mensaje_usuario"),
                "</mensaje_usuario>",
                "<contexto>",
                self._sanitize_json_block(
                    [
                        item.model_dump(by_alias=True, mode="json")
                        for item in limited_context
                    ],
                    "contexto",
                ),
                "</contexto>",
                "<preferencias_anteriores>",
                self._sanitize_json_block(
                    previous_preferences.model_dump(
                        by_alias=True,
                        mode="json",
                    )
                    if previous_preferences is not None
                    else None,
                    "preferencias_anteriores",
                ),
                "</preferencias_anteriores>",
            ]
        )
        raw = await self._validated_tool_call(
            tool_name=INTERPRET_TOOL,
            description="Registra preferencias estructuradas de una consulta.",
            schema=InterpretationToolOutput,
            system=system,
            prompt=prompt,
        )
        return self._normalize_interpretation(
            raw,
            allowed_genres=allowed_genres,
            min_year=min_year,
            max_year=max_year,
        )

    async def write(
        self,
        preferences: Preferences,
        ranked_candidates: list[RankedSeries],
        max_results: int,
        *,
        unapplied_exclusions: tuple[str, ...] = (),
        references: tuple[Series, ...] = (),
    ) -> Narrative:
        system = SYSTEM_PROMPT_WRITE.format(max_results=max_results)
        candidate_payload = [
            {
                **item.series.model_dump(by_alias=True, mode="json"),
                "matched": {
                    "genres": list(item.reasons.genres),
                    "words": list(item.reasons.words),
                },
                "score": list(item.score),
            }
            for item in ranked_candidates
        ]
        prompt = "\n".join(
            [
                "<preferencias>",
                json.dumps(
                    preferences.model_dump(by_alias=True, mode="json"),
                    ensure_ascii=False,
                ),
                "</preferencias>",
                "<exclusiones_no_aplicadas>",
                self._sanitize_json_block(
                    list(unapplied_exclusions),
                    "exclusiones_no_aplicadas",
                ),
                "</exclusiones_no_aplicadas>",
                "<referencias>",
                self._sanitize_json_block(
                    [
                        {"title": item.title, "genres": item.genres}
                        for item in references
                    ],
                    "referencias",
                ),
                "</referencias>",
                "<candidatos>",
                self._sanitize_json_block(
                    candidate_payload,
                    "candidatos",
                ),
                "</candidatos>",
            ]
        )
        narrative = await self._validated_tool_call(
            tool_name=WRITE_TOOL,
            description="Registra una narrativa basada en candidatos verificados.",
            schema=Narrative,
            system=system,
            prompt=prompt,
        )
        allowed_ids = {item.series.id for item in ranked_candidates}
        unique: list[Any] = []
        seen: set[str] = set()
        for recommendation in narrative.recommendations:
            if recommendation.id not in allowed_ids or recommendation.id in seen:
                continue
            seen.add(recommendation.id)
            unique.append(recommendation)
            if len(unique) >= max_results:
                break
        return Narrative(
            message=narrative.message,
            recommendations=unique,
        )

    async def _validated_tool_call(
        self,
        *,
        tool_name: str,
        description: str,
        schema: type[InterpretationToolOutput] | type[Narrative],
        system: str,
        prompt: str,
    ) -> Any:
        for _ in range(2):
            response = await self._create_message(
                tool_name=tool_name,
                description=description,
                schema=schema,
                system=system,
                prompt=prompt,
            )
            tool_input = next(
                (
                    block.input
                    for block in response.content
                    if getattr(block, "type", None) == "tool_use"
                    and getattr(block, "name", None) == tool_name
                ),
                None,
            )
            try:
                return schema.model_validate(tool_input)
            except ValidationError:
                continue
        raise InvalidProviderResponse()

    async def _create_message(
        self,
        *,
        tool_name: str,
        description: str,
        schema: type[InterpretationToolOutput] | type[Narrative],
        system: str,
        prompt: str,
    ) -> Any:
        try:
            return await self._client.messages.create(
                model=self._settings.anthropic_model,
                max_tokens=self._settings.anthropic_max_tokens,
                timeout=self._settings.anthropic_timeout,
                system=system,
                messages=[{"role": "user", "content": prompt}],
                tools=[
                    {
                        "name": tool_name,
                        "description": description,
                        "input_schema": schema.model_json_schema(by_alias=True),
                    }
                ],
                tool_choice={
                    "type": "tool",
                    "name": tool_name,
                    "disable_parallel_tool_use": True,
                },
            )
        except anthropic.APITimeoutError:
            raise ProviderTimeout() from None
        except anthropic.RateLimitError:
            raise RateLimited() from None
        except anthropic.APIStatusError as error:
            if error.status_code == 429:
                raise RateLimited() from None
            if error.status_code in {400, 422}:
                raise InvalidProviderResponse() from None
            raise ProviderUnavailable() from None
        except anthropic.APIConnectionError:
            raise ProviderUnavailable() from None
        except anthropic.AnthropicError:
            raise InvalidProviderResponse() from None

    def _normalize_interpretation(
        self,
        output: InterpretationToolOutput,
        *,
        allowed_genres: list[str],
        min_year: int,
        max_year: int,
    ) -> Interpretation:
        raw_preferences = output.preferences
        genres, genre_themes = translate_user_genres(
            raw_preferences.genres,
            allowed_genres,
            context=raw_preferences.description or "",
        )
        # An unknown excluded genre is ignored: as a theme it would be searched for.
        excluded, ignored_exclusions = translate_user_genres(
            raw_preferences.excluded_genres,
            allowed_genres,
            context=raw_preferences.description or "",
        )

        selected_minimum = self._clamp_year(
            raw_preferences.min_year,
            min_year,
            max_year,
        )
        selected_maximum = self._clamp_year(
            raw_preferences.max_year,
            min_year,
            max_year,
        )
        if (
            selected_minimum is not None
            and selected_maximum is not None
            and selected_minimum > selected_maximum
        ):
            selected_minimum, selected_maximum = (
                min(selected_minimum, selected_maximum),
                max(selected_minimum, selected_maximum),
            )
        years_adjusted = (
            raw_preferences.min_year is not None
            and raw_preferences.min_year != selected_minimum
        ) or (
            raw_preferences.max_year is not None
            and raw_preferences.max_year != selected_maximum
        )

        preferences = Preferences(
            genres=list(genres),
            excluded_genres=list(excluded),
            min_year=selected_minimum,
            max_year=selected_maximum,
            description=raw_preferences.description,
        )
        ignored = {value.casefold() for value in ignored_exclusions}
        themes = [
            theme
            for theme in dict.fromkeys([*genre_themes, *raw_preferences.themes])
            if theme.strip().casefold() not in ignored
        ][:5]
        return Interpretation(
            intent=output.intent,
            clarification_question=(
                output.clarification_question
                or (
                    f"Ajusté los años al rango permitido "
                    f"de {min_year} a {max_year}."
                    if years_adjusted
                    else None
                )
            ),
            preferences=preferences,
            themes=themes,
            similar_to=list(dict.fromkeys(raw_preferences.similar_to))[:5],
            ignored_exclusions=list(ignored_exclusions),
        )

    @staticmethod
    def _clamp_year(
        value: int | None,
        minimum: int,
        maximum: int,
    ) -> int | None:
        if value is None:
            return None
        return min(max(value, minimum), maximum)

    @staticmethod
    def _neutralize_close_tag(value: str, tag: str) -> str:
        return re.sub(
            rf"</\s*{re.escape(tag)}\s*>",
            f"&lt;/{tag}&gt;",
            value,
            flags=re.IGNORECASE,
        )

    @classmethod
    def _sanitize_json_block(cls, value: Any, tag: str) -> str:
        serialized = json.dumps(value, ensure_ascii=False)
        return cls._neutralize_close_tag(serialized, tag)
