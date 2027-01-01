"""Pure unit tests of the priority formula - no database needed."""
from datetime import datetime, timedelta

from app.services.priority_service import (
    urgency_factor, importance_factor, weakness_factor, pressure_factor,
)
from app.services.availability_service import minutes_between


def test_urgency_decreases_with_time():
    assert urgency_factor(0) == 1.0
    assert urgency_factor(1) > urgency_factor(3) > urgency_factor(14)


def test_importance_uses_weight_and_type():
    assert importance_factor("exam", 30) > importance_factor("quiz", 5)
    assert importance_factor("exam", None) > importance_factor("reading", None)


def test_weakness_higher_for_low_grades_and_hard_courses():
    assert weakness_factor(55, 4) > weakness_factor(95, 2)
    assert 0 <= weakness_factor(None, 3) <= 1


def test_pressure_caps_at_one():
    assert pressure_factor(300, 100) == 1.0
    assert pressure_factor(60, 600) == 0.1


def test_minutes_between_uses_weekly_availability():
    week = {d: 120 for d in range(7)}
    start = datetime(2030, 1, 7, 8, 0)               # 08:00
    end = start + timedelta(days=2, hours=16)        # two full days later at midnight
    assert minutes_between(week, start, end) == 360  # today + 2 full days
    assert minutes_between(week, start, start - timedelta(hours=1)) == 0
    # exam at 08:00 tomorrow: only today counts
    assert minutes_between(week, start, datetime(2030, 1, 8, 8, 0)) == 120
