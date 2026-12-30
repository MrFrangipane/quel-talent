"""Times are stored in UTC, without an offset, and shown in French time."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

FRANCE = ZoneInfo("Europe/Paris")


def utc_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def to_french_time(moment: datetime) -> datetime:
    """A stored time, as a clock in France shows it."""
    return moment.replace(tzinfo=UTC).astimezone(FRANCE)
