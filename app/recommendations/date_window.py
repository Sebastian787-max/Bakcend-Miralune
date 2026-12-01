"""Pure date-window construction for series discovery."""

from datetime import date

from .year_range import allowed_year_range


def build_date_window(
    min_year: int | None,
    max_year: int | None,
    today: date,
    exclude_future: bool,
) -> tuple[date, date]:
    """Build inclusive discovery dates from optional user years."""
    minimum_allowed, maximum_allowed = allowed_year_range(today)
    selected_minimum = minimum_allowed if min_year is None else min_year
    selected_maximum = maximum_allowed if max_year is None else max_year

    date_from = date(selected_minimum, 1, 1)
    date_to = date(selected_maximum, 12, 31)
    if exclude_future and date_to > today:
        date_to = today
    return date_from, date_to
