from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from app.config import settings
from app.models.availability import Availability
from app.schemas.availability import WeekAvailability


def get_week(db: Session, student_id: str) -> dict[int, int]:
    """Minutes per weekday (0=Mon..6=Sun). Days the student never set fall back to the default."""
    week = {d: settings.DEFAULT_DAILY_MINUTES for d in range(7)}
    for row in db.query(Availability).filter(Availability.student_id == student_id).all():
        week[row.weekday] = row.minutes
    return week


def set_week(db: Session, student_id: str, data: WeekAvailability) -> dict[int, int]:
    existing = {
        row.weekday: row
        for row in db.query(Availability).filter(Availability.student_id == student_id).all()
    }
    for day in data.days:
        if day.weekday in existing:
            existing[day.weekday].minutes = day.minutes
        else:
            db.add(Availability(student_id=student_id, weekday=day.weekday, minutes=day.minutes))
    db.commit()
    return get_week(db, student_id)


def minutes_for_date(week: dict[int, int], d: date) -> int:
    return week[d.weekday()]


STUDY_START_HOUR = 8    # assume studying happens between 08:00 ...
STUDY_END_HOUR = 24     # ... and midnight


def _study_hours_between(a: datetime, b: datetime) -> float:
    """Hours of the 08:00-24:00 study window that fall between a and b on the same day."""
    day_start = a.replace(hour=STUDY_START_HOUR, minute=0, second=0, microsecond=0)
    lo = max(a, day_start)
    hi = b
    return max(0.0, (hi - lo).total_seconds() / 3600)


def minutes_between(week: dict[int, int], start: datetime, end: datetime) -> int:
    """
    Study minutes the student realistically has from `start` until `end` (a deadline),
    using their weekly availability. Partial days (rest of today, morning of the
    deadline day) count proportionally - an exam at 08:00 leaves no time that morning.
    """
    if end <= start:
        return 0
    window = STUDY_END_HOUR - STUDY_START_HOUR
    if start.date() == end.date():
        frac = _study_hours_between(start, end) / window
        return int(week[start.weekday()] * min(1.0, frac))

    midnight = datetime.combine(start.date() + timedelta(days=1), datetime.min.time())
    total = week[start.weekday()] * min(1.0, _study_hours_between(start, midnight) / window)
    day = start.date() + timedelta(days=1)
    while day < end.date():
        total += week[day.weekday()]
        day += timedelta(days=1)
    end_day_start = datetime.combine(end.date(), datetime.min.time())
    total += week[end.weekday()] * min(1.0, _study_hours_between(end_day_start, end) / window)
    return int(total)
