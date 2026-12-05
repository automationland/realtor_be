from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from app.interfaces.jobs.base import Schedule

TZ = ZoneInfo('Asia/Ho_Chi_Minh')


def test_parse_weekly_and_off():
    assert Schedule.parse('mon 03:00') == Schedule(0, 3, 0)
    assert Schedule.parse('daily 02:30') == Schedule(None, 2, 30)
    assert Schedule.parse('off') is None
    with pytest.raises(ValueError):
        Schedule.parse('every day')


def test_weekly_last_due_is_previous_monday():
    now = datetime(2026, 12, 5, 10, 0, tzinfo=TZ)
    assert Schedule(0, 3, 0).last_due(now) == datetime(2026, 11, 30, 3, 0, tzinfo=TZ)


def test_weekly_same_day_before_time_goes_back_a_week():
    now = datetime(2026, 11, 30, 2, 0, tzinfo=TZ)
    assert Schedule(0, 3, 0).last_due(now) == datetime(2026, 11, 23, 3, 0, tzinfo=TZ)


def test_daily_last_due():
    now = datetime(2026, 12, 5, 1, 0, tzinfo=TZ)
    assert Schedule(None, 2, 30).last_due(now) == datetime(2026, 12, 4, 2, 30, tzinfo=TZ)
