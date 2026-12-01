"""Manual TMDB smoke checks. Not a pytest test."""

import asyncio
import sys
import unicodedata
from datetime import date
from pathlib import Path

import httpx

sys.stdout.reconfigure(encoding="utf-8")

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.clock import SystemClock  # noqa: E402
from app.core.settings import Settings  # noqa: E402
from app.integrations.tmdb_client import TmdbClient  # noqa: E402
from app.recommendations import translate_user_genres  # noqa: E402
from app.recommendations.year_range import allowed_year_range  # noqa: E402
from app.schemas import Series  # noqa: E402
from app.services.ports import DiscoverCriteria  # noqa: E402


def normalize(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    return "".join(
        character
        for character in decomposed
        if not unicodedata.combining(character)
    )


def find_genre(genres: list[str], expected_parts: tuple[str, ...]) -> str:
    normalized = {normalize(genre): genre for genre in genres}
    for expected in expected_parts:
        for name, original in normalized.items():
            if expected in name:
                return original
    raise RuntimeError("No se encontró el género requerido en la lista de TMDB")


def print_series(series: Series) -> None:
    rating = "None" if series.rating is None else f"{series.rating:.1f}"
    poster = "sí" if series.poster_url else "no"
    print(
        f"- {series.id} | {series.title} | {series.first_air_date} | "
        f"{', '.join(series.genres)} | rating={rating} | póster={poster}"
    )


async def main() -> None:
    settings = Settings()
    if (
        settings.tmdb_read_token is None
        or not settings.tmdb_read_token.get_secret_value().strip()
    ):
        raise SystemExit("TMDB_READ_TOKEN está vacío o no está configurado.")

    today = SystemClock().today()
    minimum_year, _ = allowed_year_range(today)
    date_from = date(minimum_year, 1, 1)
    date_to = today

    all_results: dict[tuple[str, str], Series] = {}

    async with httpx.AsyncClient() as http_client:
        client = TmdbClient(http_client, settings)

        genres = await client.list_genres()
        print("1) Géneros TMDB")
        print("\n".join(f"- {genre}" for genre in genres) or "- (ninguno)")

        (mystery_genre,), unresolved_mystery = translate_user_genres(
            ["suspenso"],
            genres,
        )
        (science_fiction_genre,), unresolved_scifi = translate_user_genres(
            ["ciencia ficción"],
            genres,
        )
        (comedy_genre,), unresolved_comedy = translate_user_genres(
            ["comedia"],
            genres,
        )
        if unresolved_mystery or unresolved_scifi or unresolved_comedy:
            raise RuntimeError("No se pudieron traducir los géneros de la prueba")

        first_result = await client.discover(
            DiscoverCriteria(
                genres=(mystery_genre,),
                themes=("time travel",),
                date_from=date_from,
                date_to=date_to,
                page=1,
            )
        )
        first = first_result.series
        for item in first:
            all_results[(item.source, item.id)] = item
        print(
            "\n2) Discover misterio + time travel "
            f"(género usado: {mystery_genre})"
        )
        for item in first[:10]:
            print_series(item)

        absurd_theme = "zzzxqwv"
        absurd_result = await client.discover(
            DiscoverCriteria(
                themes=(absurd_theme,),
                date_from=date_from,
                date_to=date_to,
                page=1,
            )
        )
        absurd = absurd_result.series
        for item in absurd:
            all_results[(item.source, item.id)] = item
        print(f"\n3) Discover tema absurdo ({absurd_theme})")
        print(f"Cantidad: {len(absurd)}")
        for item in absurd[:5]:
            print_series(item)
        if not absurd_result.keyword_matches:
            print("Keyword resuelto por el adaptador: ninguno")
        else:
            for match in absurd_result.keyword_matches:
                print(
                    "Keyword resuelto por el adaptador: "
                    f"id={match.keyword_id}, name={match.keyword_name}, "
                    f"exact={match.exact}"
                )
        if absurd_result.unresolved_themes:
            print(
                "Temas no resueltos: "
                f"{', '.join(absurd_result.unresolved_themes)}"
            )

        keyword_themes = ("heist", "small town", "revenge")
        keyword_result = await client.discover(
            DiscoverCriteria(
                themes=keyword_themes,
                date_from=date_from,
                date_to=date_to,
                page=1,
            )
        )
        for item in keyword_result.series:
            all_results[(item.source, item.id)] = item
        print(
            "\n3b) Resolución de keywords múltiples "
            f"({', '.join(keyword_themes)})"
        )
        print(f"Cantidad: {len(keyword_result.series)}")
        for match in keyword_result.keyword_matches:
            print(
                f"- theme={match.theme} | id={match.keyword_id} | "
                f"name={match.keyword_name} | exact={str(match.exact).lower()}"
            )
        if keyword_result.unresolved_themes:
            print(
                "Temas no resueltos: "
                f"{', '.join(keyword_result.unresolved_themes)}"
            )

        filtered_result = await client.discover(
            DiscoverCriteria(
                genres=(science_fiction_genre,),
                excluded_genres=(comedy_genre,),
                date_from=date_from,
                date_to=date_to,
                page=1,
            )
        )
        filtered = filtered_result.series
        for item in filtered:
            all_results[(item.source, item.id)] = item
        excluded_normalized = normalize(comedy_genre)
        failures = [
            item
            for item in filtered
            if excluded_normalized
            in {normalize(genre) for genre in item.genres}
        ]
        print(
            "\n4) Exclusión de género "
            f"(incluido={science_fiction_genre}, excluido={comedy_genre})"
        )
        if failures:
            print("FALLOS")
            for item in failures:
                print_series(item)
        else:
            print("OK")

    unique_results = list(all_results.values())
    date_violations = [
        item
        for item in unique_results
        if item.first_air_date < date_from or item.first_air_date > today
    ]
    without_synopsis = sum(item.synopsis is None for item in unique_results)
    without_poster = sum(item.poster_url is None for item in unique_results)

    print("\n5) Comprobaciones automáticas")
    print(f"Series únicas verificadas: {len(unique_results)}")
    print(
        "Series con fecha antes de 2017 o posterior a hoy: "
        f"{len(date_violations)}"
    )
    print(f"Series sin sinopsis: {without_synopsis}")
    print(f"Series sin póster: {without_poster}")


if __name__ == "__main__":
    asyncio.run(main())
