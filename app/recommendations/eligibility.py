"""Pure eligibility rules for verified series."""

from datetime import date

from app.schemas import Series

from .date_window import build_date_window


def is_series_eligible(
    series: Series,
    today: date,
    exclude_future: bool,
) -> bool:
    """Return whether a series has a verified date in the allowed window."""
    first_air_date = getattr(series, "first_air_date", None)
    if not isinstance(first_air_date, date):
        return False

    date_from, date_to = build_date_window(
        min_year=None,
        max_year=None,
        today=today,
        exclude_future=exclude_future,
    )
    return date_from <= first_air_date <= date_to
