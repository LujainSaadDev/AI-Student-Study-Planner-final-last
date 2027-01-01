"""
Module 6 - performance: grade history, plan completion and streaks.
These numbers feed back into the planner ("weakness" in the priority score and
the adaptive daily load), which is what makes the plan learn from the student.
"""
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.time import today_local
from app.models.course import Course
from app.models.grade import Grade
from app.models.plan import StudyPlan
from app.models.task import Task
from app.schemas.grade import GradeCreate, CoursePerformance, PerformanceSummary
from app.services.common import get_owned_or_404
from app.services.course_service import get_course


# ---------- grades CRUD ----------
def list_grades(db: Session, student_id: str, course_id: int | None = None) -> list[Grade]:
    q = db.query(Grade).filter(Grade.student_id == student_id)
    if course_id is not None:
        q = q.filter(Grade.course_id == course_id)
    return q.order_by(Grade.taken_on.desc(), Grade.id.desc()).all()


def create_grade(db: Session, student_id: str, data: GradeCreate) -> Grade:
    get_course(db, student_id, data.course_id)
    grade = Grade(student_id=student_id, **data.model_dump())
    db.add(grade)
    db.commit()
    db.refresh(grade)
    return grade


def delete_grade(db: Session, student_id: str, grade_id: int) -> None:
    grade = get_owned_or_404(db, Grade, grade_id, student_id, "Grade")
    db.delete(grade)
    db.commit()


# ---------- analytics ----------
def course_averages(db: Session, student_id: str) -> dict[int, float]:
    """Average percentage per course, e.g. {3: 71.5}. Courses with no grades are absent."""
    sums: dict[int, list[float]] = {}
    for g in db.query(Grade).filter(Grade.student_id == student_id).all():
        sums.setdefault(g.course_id, []).append(100 * g.score / g.max_score)
    return {cid: round(sum(v) / len(v), 1) for cid, v in sums.items()}


def _recent_plans(db: Session, student_id: str, days: int) -> list[StudyPlan]:
    today = today_local()
    return (
        db.query(StudyPlan)
        .filter(
            StudyPlan.student_id == student_id,
            StudyPlan.plan_date >= today - timedelta(days=days - 1),
            StudyPlan.plan_date <= today,
        )
        .all()
    )


def completion_rate(db: Session, student_id: str, days: int = 7) -> float | None:
    """
    Share of planned minutes the student actually finished in past days.
    Today's plan is excluded (it's still in progress). None = not enough history.
    """
    today = today_local()
    planned = done = 0
    for plan in _recent_plans(db, student_id, days + 1):
        if plan.plan_date >= today:
            continue
        for item in plan.items:
            planned += item.minutes
            if item.completed:
                done += item.minutes
    if planned == 0:
        return None
    return round(done / planned, 2)


def streak_days(db: Session, student_id: str) -> int:
    """Consecutive days (ending today or yesterday) with at least one finished study block."""
    plans = (
        db.query(StudyPlan)
        .filter(StudyPlan.student_id == student_id)
        .order_by(StudyPlan.plan_date.desc())
        .limit(120)
        .all()
    )
    active = {p.plan_date for p in plans if any(i.completed for i in p.items)}
    day = today_local()
    if day not in active:
        day -= timedelta(days=1)  # today isn't over yet - don't break the streak
    streak = 0
    while day in active:
        streak += 1
        day -= timedelta(days=1)
    return streak


def summary(db: Session, student_id: str) -> PerformanceSummary:
    from app.services.priority_service import rank_tasks  # local import avoids a cycle

    averages = course_averages(db, student_id)
    plans = _recent_plans(db, student_id, 7)
    planned_by_course: dict[int, int] = {}
    done_by_course: dict[int, int] = {}
    for plan in plans:
        for item in plan.items:
            cid = item.task.course_id
            planned_by_course[cid] = planned_by_course.get(cid, 0) + item.minutes
            if item.completed:
                done_by_course[cid] = done_by_course.get(cid, 0) + item.minutes

    open_tasks = db.query(Task).filter(Task.student_id == student_id, Task.status != "done").all()
    courses_out = []
    for c in db.query(Course).filter(Course.student_id == student_id).order_by(Course.name).all():
        grades_count = db.query(Grade).filter(Grade.course_id == c.id).count()
        courses_out.append(
            CoursePerformance(
                course_id=c.id,
                course_name=c.name,
                color=c.color,
                average_percent=averages.get(c.id),
                grades_count=grades_count,
                open_tasks=sum(1 for t in open_tasks if t.course_id == c.id),
                minutes_planned_7d=planned_by_course.get(c.id, 0),
                minutes_done_7d=done_by_course.get(c.id, 0),
            )
        )

    ranked = rank_tasks(db, student_id)
    return PerformanceSummary(
        courses=courses_out,
        completion_rate_7d=completion_rate(db, student_id),
        minutes_done_7d=sum(done_by_course.values()),
        streak_days=streak_days(db, student_id),
        open_tasks=len(open_tasks),
        overdue_tasks=sum(1 for r in ranked if r.overdue),
        at_risk_tasks=sum(1 for r in ranked if r.at_risk and not r.overdue),
    )
