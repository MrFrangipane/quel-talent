from datetime import UTC, datetime, timedelta

import pytest

from app.shared.domain.clock import to_french_time, utc_now


def test_utc_now_has_no_offset():
    now = utc_now()
    assert now.tzinfo is None
    assert abs(datetime.now(UTC).replace(tzinfo=None) - now) < timedelta(seconds=5)


@pytest.mark.parametrize(
    ("stored", "shown"),
    [
        (datetime(2026, 1, 15, 12, 0), "15/01/2026 13:00"),  # winter
        (datetime(2026, 7, 15, 12, 0), "15/07/2026 14:00"),  # summer
        (datetime(2026, 7, 15, 22, 30), "16/07/2026 00:30"),  # already the next day in France
    ],
)
def test_to_french_time(stored, shown):
    assert to_french_time(stored).strftime("%d/%m/%Y %H:%M") == shown
