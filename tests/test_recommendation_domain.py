import ast
from datetime import date
from pathlib import Path

import pytest

from app.recommendations import (
    allowed_year_range,
    build_date_window,
    deduplicate_series,
    is_series_eligible,
    rank_series,
    select_recommendations,
    translate_user_genres,
)
from app.schemas import Preferences, Series


def series(
    series_id: str,
    *,
    title: str | None = None,
    first_air_date: date | str = date(2024, 1, 1),
    genres: list[str] | None = None,
    synopsis: str | None = None,
    rating: float | None = 8.0,
    source: str = "tmdb",
) -> Series:
    return Series(
        id=series_id,
        source=source,
        title=title or f"Series {series_id}",
        first_air_date=first_air_date,
        genres=genres or ["Drama"],
        synopsis=synopsis,
        rating=rating,
    )


def preferences(**values: object) -> Preferences:
    return Preferences.model_validate(values)


def test_date_window_uses_allowed_range_defaults() -> None:
    today = date(2026, 6, 15)

    date_from, date_to = build_date_window(None, None, today, True)

    assert date_from == date(2017, 1, 1)
    assert date_to == today
    assert allowed_year_range(today) == (2017, 2026)


def test_date_window_keeps_full_year_when_future_is_allowed() -> None:
    today = date(2026, 6, 15)

    assert build_date_window(None, None, today, False) == (
        date(2017, 1, 1),
        date(2026, 12, 31),
    )


@pytest.mark.parametrize(
    ("release_date", "eligible"),
    [
        (date(2016, 12, 31), False),
        (date(2017, 1, 1), True),
        (date(2026, 11, 30), True),
        (date(2027, 1, 1), False),
    ],
)
def test_eligibility_boundaries(
    release_date: date,
    eligible: bool,
) -> None:
    candidate = series("boundary", first_air_date=release_date)

    assert is_series_eligible(
        candidate,
        date(2026, 11, 30),
        exclude_future=False,
    ) is eligible


def test_clock_year_change_moves_eligible_upper_bound() -> None:
    candidate = series("future-year", first_air_date=date(2027, 1, 1))

    assert not is_series_eligible(candidate, date(2026, 12, 31), False)
    assert is_series_eligible(candidate, date(2027, 1, 1), False)


@pytest.mark.parametrize(
    ("exclude_future", "eligible"),
    [(True, False), (False, True)],
)
def test_future_release_inside_current_year_depends_on_flag(
    exclude_future: bool,
    eligible: bool,
) -> None:
    candidate = series("future", first_air_date=date(2026, 12, 25))

    assert (
        is_series_eligible(
            candidate,
            date(2026, 6, 15),
            exclude_future,
        )
        is eligible
    )


def test_series_without_verified_date_is_ineligible() -> None:
    candidate = Series.model_construct(
        id="missing-date",
        source="tmdb",
        title="Missing date",
        first_air_date=None,
        genres=["Drama"],
    )

    assert not is_series_eligible(candidate, date(2026, 1, 1), False)


def test_deduplication_keeps_first_source_and_id_appearance() -> None:
    first = series("same", title="First")
    duplicate = series("same", title="Duplicate")
    different_source = series("same", title="Other source", source="other")

    result = deduplicate_series([first, duplicate, different_source])

    assert [(item.source, item.title) for item in result] == [
        ("tmdb", "First"),
        ("other", "Other source"),
    ]


def test_explicit_mystery_filter_accepts_at_least_one_match() -> None:
    mystery = series("mystery", genres=["Drama", "Misterio"])
    comedy = series("comedy", genres=["Comedia"])

    result = select_recommendations(
        [mystery, comedy],
        preferences(genres=["MISTÉRIO"]),
        date(2026, 6, 15),
        False,
        8,
    )

    assert [item.series.id for item in result] == ["mystery"]


def test_excluded_genre_removes_any_candidate_with_that_genre() -> None:
    excluded = series("excluded", genres=["Misterio", "Terror"])
    allowed = series("allowed", genres=["Misterio", "Drama"])

    result = select_recommendations(
        [excluded, allowed],
        preferences(genres=["Misterio"], excludedGenres=["TÉRROR"]),
        date(2026, 6, 15),
        False,
        8,
    )

    assert [item.series.id for item in result] == ["allowed"]


def test_explicit_years_filter_release_date_year() -> None:
    too_old = series("old", first_air_date=date(2019, 12, 31))
    included = series("included", first_air_date=date(2020, 1, 1))
    too_new = series("new", first_air_date=date(2021, 1, 1))

    result = select_recommendations(
        [too_old, included, too_new],
        preferences(minYear=2020, maxYear=2020),
        date(2026, 6, 15),
        False,
        8,
    )

    assert [item.series.id for item in result] == ["included"]


def test_more_genre_matches_rank_before_fewer_matches() -> None:
    one_match = series("one", title="One", genres=["Misterio"])
    two_matches = series(
        "two",
        title="Two",
        genres=["Misterio", "Ciencia ficción"],
    )

    result = select_recommendations(
        [one_match, two_matches],
        preferences(genres=["Misterio", "Ciencia ficcion"]),
        date(2026, 6, 15),
        False,
        8,
    )

    assert [item.series.id for item in result] == ["two", "one"]
    assert result[0].score == (2, 0)
    assert result[0].reasons.genres == ("Misterio", "Ciencia ficción")


def test_broad_recommendations_prioritize_new_genres() -> None:
    result = select_recommendations(
        [
            series("crime", genres=["Crimen", "Drama"], rating=9.0),
            series("repeat", genres=["Crimen", "Drama"], rating=8.9),
            series("comedy", genres=["Comedia"], rating=7.0),
            series("mystery", genres=["Misterio"], rating=6.0),
        ],
        preferences(),
        date(2026, 6, 15),
        False,
        3,
        diversify=True,
    )

    assert [item.series.id for item in result] == [
        "crime",
        "comedy",
        "mystery",
    ]


def test_description_and_theme_words_are_normalized_in_ranking() -> None:
    temporal = series(
        "temporal",
        title="Luna temporal",
        synopsis="Un viaje por estaciones imposibles.",
    )
    unrelated = series("unrelated", title="Puerto gris")

    result = rank_series(
        [unrelated, temporal],
        preferences(description="Con una LUNA"),
        themes=("viaje temporal",),
    )

    assert [item.series.id for item in result] == ["temporal", "unrelated"]
    assert result[0].reasons.words == ("luna", "temporal", "viaje")


def test_description_without_matches_has_zero_word_score() -> None:
    result = rank_series(
        [series("unmatched", synopsis="Historia cotidiana")],
        preferences(description="dragones del espacio"),
    )

    assert result[0].score == (0, 0)
    assert result[0].reasons.words == ()


def test_rating_then_title_provide_stable_tie_breaking() -> None:
    candidates = [
        series("2", title="Zulu", rating=8.0),
        series("3", title="Beta", rating=8.0),
        series("1", title="Alpha", rating=8.0),
        series("4", title="Aardvark", rating=None),
    ]

    result = rank_series(candidates, Preferences())

    assert [item.series.title for item in result] == [
        "Alpha",
        "Beta",
        "Zulu",
        "Aardvark",
    ]


def test_selection_returns_at_most_the_requested_results() -> None:
    candidates = [series(str(index), rating=float(index)) for index in range(10)]

    result = select_recommendations(
        candidates,
        Preferences(),
        date(2026, 6, 15),
        False,
        3,
    )

    assert len(result) == 3
    assert [item.series.rating for item in result] == [9.0, 8.0, 7.0]


def test_selection_returns_empty_without_inventing_data() -> None:
    result = select_recommendations(
        [series("comedy", genres=["Comedia"])],
        preferences(genres=["Misterio"]),
        date(2026, 6, 15),
        False,
        8,
    )

    assert result == []


def test_recommendation_domain_does_not_import_external_layers() -> None:
    root = Path(__file__).parents[1] / "app" / "recommendations"
    forbidden = {"httpx", "fastapi", "anthropic"}

    imports: set[str] = set()
    for path in root.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module.split(".")[0])

    assert imports.isdisjoint(forbidden)


TMDB_GENRES = [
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
]


@pytest.mark.parametrize(
    ("user_genre", "expected"),
    [
        ("ciencia ficción", "Sci-Fi & Fantasy"),
        ("fantasía", "Sci-Fi & Fantasy"),
        ("acción", "Action & Adventure"),
        ("aventuras", "Action & Adventure"),
        ("suspenso", "Misterio"),
        ("intriga", "Misterio"),
        ("bélico", "War & Politics"),
        ("política", "War & Politics"),
        ("telenovela", "Soap"),
        ("infantil", "Kids"),
        ("familiar", "Familia"),
        ("vaqueros", "Western"),
    ],
)
def test_user_genres_are_translated_to_exact_tmdb_names(
    user_genre: str,
    expected: str,
) -> None:
    genres, themes = translate_user_genres([user_genre], TMDB_GENRES)

    assert genres == (expected,)
    assert themes == ()


def test_suspense_with_crimes_also_includes_crime_genre() -> None:
    genres, themes = translate_user_genres(
        ["suspenso"],
        TMDB_GENRES,
        context="suspenso con delitos y un asesinato",
    )

    assert genres == ("Misterio", "Crimen")
    assert themes == ()


def test_genre_without_clear_equivalence_becomes_theme() -> None:
    genres, themes = translate_user_genres(
        ["romance nostálgico"],
        TMDB_GENRES,
    )

    assert genres == ()
    assert themes == ("romance nostálgico",)
