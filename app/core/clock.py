"""Injectable clock abstractions."""

from datetime import date
from typing import Protocol


class Clock(Protocol):
    """Provides the current date for time-dependent validation."""

    def today(self) -> date:
        """Return the current date."""
        ...


class SystemClock:
    """Clock backed by the system date."""

    def today(self) -> date:
        return date.today()


def get_clock() -> Clock:
    """Provide the default system clock."""
    return SystemClock()
