"""The settlement guard: a digest can only be built for a date that has
fully closed out. Today's data is still arriving, so it is never reported -
not even a partial view of it.
"""

from datetime import date


class UnsettledDateError(ValueError):
    """Raised when a digest is requested for today or a future date."""


def assert_settled(for_date: date, today: date) -> None:
    if for_date >= today:
        raise UnsettledDateError(
            f"{for_date.isoformat()} is not settled yet (today is {today.isoformat()})"
        )
