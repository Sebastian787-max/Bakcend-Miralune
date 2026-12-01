"""Shared rules for the allowed series release year."""

from datetime import date

MIN_RELEASE_YEAR = 2017


def allowed_year_range(today: date) -> tuple[int, int]:
    """Return the inclusive release year range for a given date."""
    return MIN_RELEASE_YEAR, today.year
