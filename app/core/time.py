"""
One place that decides what "now" and "today" mean.
All dates in the database are stored as naive local times in settings.TIMEZONE,
which is what a student types into a form ("the exam is on the 14th at 10:00").
"""
from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.config import settings


def now_local() -> datetime:
    # On Windows the time-zone database comes from the "tzdata" package (in requirements.txt).
    return datetime.now(ZoneInfo(settings.TIMEZONE)).replace(tzinfo=None)


def today_local() -> date:
    return now_local().date()
