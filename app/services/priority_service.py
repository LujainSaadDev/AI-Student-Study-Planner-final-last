"""
The priority engine - the "brain" that decides what matters most right now.

Every open task gets four factors, each between 0 and 1:

  urgency    - how close the deadline is          1 / (1 + days_left / 2)
  importance - how much it counts                  weight % of the grade + type of task
  weakness   - how much the student struggles      low average grade + self-rated difficulty
  pressure   - is there enough time left?          remaining work / study time until deadline

  score = 100 * (0.30*urgency + 0.25*importance + 0.15*weakness + 0.30*pressure)

The weights live in app/config.py. This part is deterministic and explainable:
the same data always gives the same order, and every score can be shown as a
breakdown. The AI (ai_service.py) then builds the day's schedule on top of it.
Full explanation in Arabic: docs/ALGORITHM_AR.md
"""
import math
from datetime import datetime

from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.core.arabic import ar_days, ar_minutes
from app.core.time import now_local
from app.models.task import Task
from app.schemas.plan import PriorityOut, PriorityBreakdown
from app.services.availability_service import get_week, minutes_between
from app.services.performance_service import course_averages

# How much each kind of task matters when the student didn't give a weight.
TYPE_IMPORTANCE = {"exam": 0.9, "project": 0.8, "assignment": 0.6, "quiz": 0.5, "reading": 0.3}

# Arabic labels used in explanations
TYPE_AR = {"exam": "اختبار", "quiz": "كويز", "assignment": "واجب", "project": "مشروع", "reading": "مراجعة/قراءة"}


def remaining_minutes(task: Task) -> int:
    left = task.estimated_minutes * (100 - task.progress) / 100
    return max(15, math.ceil(left)) if task.progress < 100 else 0


def urgency_factor(days_left: float) -> float:
    if days_left <= 0:
        return 1.0
    return 1 / (1 + days_left / 2)  # 1 day -> 0.67, 2 days -> 0.5, 1 week -> 0.22


def importance_factor(task_type: str, weight: float | None) -> float:
    type_part = TYPE_IMPORTANCE.get(task_type, 0.5)
    if weight is None:
        return type_part
    weight_part = min(1.0, weight / 30)  # anything worth 30%+ of the grade is maximally important
    return 0.6 * weight_part + 0.4 * type_part


def weakness_factor(average_percent: float | None, difficulty: int) -> float:
    grade_part = 0.5 if average_percent is None else max(0.0, min(1.0, 1 - average_percent / 100))
    difficulty_part = (difficulty - 1) / 4
    return 0.7 * grade_part + 0.3 * difficulty_part


def pressure_factor(remaining: int, available_until_due: int) -> float:
    return min(1.0, remaining / max(available_until_due, 1))


def explain(task: Task, days_left: float, avg: float | None, b: PriorityBreakdown,
            remaining: int, available: int) -> str:
    """Short human explanation of the strongest reasons behind a score."""
    reasons: list[tuple[float, str]] = []
    if days_left <= 0:
        reasons.append((2.0, "تجاوزت موعدها النهائي"))
    elif days_left < 1:
        hours = max(1, round(days_left * 24))
        reasons.append((b.urgency, "موعدها خلال ساعة" if hours == 1 else f"موعدها خلال {hours} ساعة"))
    else:
        reasons.append((b.urgency, f"موعدها بعد {ar_days(days_left)}"))
    if task.weight:
        reasons.append((b.importance, f"وزنها {task.weight:g}% من الدرجة"))
    else:
        reasons.append((b.importance * 0.8, f"نوعها {TYPE_AR.get(task.task_type, task.task_type)}"))
    if avg is not None:
        reasons.append((b.weakness, f"مستواك في المادة {avg:g}%"))
    if remaining > available:
        reasons.append((1.5, f"تحتاج {ar_minutes(remaining)} ووقتك المتاح قبل الموعد {ar_minutes(available)} فقط"))
    elif b.pressure >= 0.4:
        reasons.append((b.pressure, f"متبقي {ar_minutes(remaining)} من العمل"))
    reasons.sort(key=lambda r: r[0], reverse=True)
    return "، ".join(text for _, text in reasons[:2])


def score_task(task: Task, now: datetime, week: dict[int, int], averages: dict[int, float]) -> PriorityOut:
    days_left = (task.due_date - now).total_seconds() / 86400
    remaining = remaining_minutes(task)
    available = minutes_between(week, now, task.due_date)
    avg = averages.get(task.course_id)

    b = PriorityBreakdown(
        urgency=round(urgency_factor(days_left), 3),
        importance=round(importance_factor(task.task_type, task.weight), 3),
        weakness=round(weakness_factor(avg, task.course.difficulty), 3),
        pressure=round(pressure_factor(remaining, available), 3),
    )
    score = 100 * (
        settings.W_URGENCY * b.urgency
        + settings.W_IMPORTANCE * b.importance
        + settings.W_WEAKNESS * b.weakness
        + settings.W_PRESSURE * b.pressure
    )
    return PriorityOut(
        task_id=task.id,
        title=task.title,
        task_type=task.task_type,
        course_id=task.course_id,
        course_name=task.course.name,
        course_color=task.course.color,
        due_date=task.due_date,
        days_left=round(days_left, 2),
        progress=task.progress,
        remaining_minutes=remaining,
        available_minutes_until_due=available,
        score=round(score, 1),
        breakdown=b,
        overdue=days_left <= 0,
        at_risk=remaining > available,
        explanation=explain(task, days_left, avg, b, remaining, available),
    )


def rank_tasks(db: Session, student_id: str, now: datetime | None = None) -> list[PriorityOut]:
    """All open tasks of a student, highest priority first."""
    now = now or now_local()
    tasks = (
        db.query(Task)
        .options(joinedload(Task.course))
        .filter(Task.student_id == student_id, Task.status != "done")
        .all()
    )
    week = get_week(db, student_id)
    averages = course_averages(db, student_id)
    ranked = [score_task(t, now, week, averages) for t in tasks]
    ranked.sort(key=lambda p: (p.score, -p.days_left), reverse=True)
    return ranked
