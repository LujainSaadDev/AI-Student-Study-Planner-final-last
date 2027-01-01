"""
Module 4 - planning. Orchestrates one "generate my plan" request:

  1. how much time does the student have today?     (availability_service)
  2. adapt it to how much they really finish         (performance_service)
  3. rank every open task                            (priority_service)
  4. let the AI build the day, or fall back to rules (ai_service / scheduler_service)
  5. save the plan; ticking a block off moves the task's progress forward
"""
import json
import logging
from datetime import date, datetime, time

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.time import now_local, today_local
from app.models.plan import StudyPlan, PlanItem
from app.models.student import Student
from app.models.task import Task
from app.schemas.plan import GeneratePlanRequest, PlanOut, PlanItemOut
from app.services import ai_service
from app.services.availability_service import get_week, minutes_for_date
from app.services.performance_service import completion_rate, course_averages
from app.services.priority_service import rank_tasks
from app.services.scheduler_service import build_rule_plan, rule_summary, schedulable
from app.services.task_service import _sync_status

log = logging.getLogger(__name__)

LOW_COMPLETION = 0.6   # below this, the student is planning more than they can do
LIGHTER_LOAD = 0.85    # ... so plan 85% of their stated time


def to_out(plan: StudyPlan, notice: str | None = None) -> PlanOut:
    items = [
        PlanItemOut(
            id=i.id,
            position=i.position,
            task_id=i.task_id,
            task_title=i.task.title,
            task_type=i.task.task_type,
            course_name=i.task.course.name,
            course_color=i.task.course.color,
            minutes=i.minutes,
            reason=i.reason,
            completed=i.completed,
        )
        for i in sorted(plan.items, key=lambda x: x.position)
    ]
    return PlanOut(
        id=plan.id,
        plan_date=plan.plan_date,
        available_minutes=plan.available_minutes,
        planned_minutes=sum(i.minutes for i in items),
        source=plan.source,
        summary=plan.summary,
        tips=json.loads(plan.tips) if plan.tips else [],
        items=items,
        notice=notice if notice is not None else plan.notice,
    )


def get_plan(db: Session, student_id: str, plan_date: date) -> StudyPlan | None:
    return (
        db.query(StudyPlan)
        .filter(StudyPlan.student_id == student_id, StudyPlan.plan_date == plan_date)
        .first()
    )


def generate_plan(db: Session, student: Student, req: GeneratePlanRequest) -> PlanOut:
    sid = student.student_id
    today = today_local()
    plan_date = req.plan_date or today
    if plan_date < today:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Cannot plan a day in the past")

    week = get_week(db, sid)
    available = req.available_minutes if req.available_minutes is not None else minutes_for_date(week, plan_date)

    # Keep blocks the student already finished today; only re-plan the rest.
    plan = get_plan(db, sid, plan_date)
    kept: list[PlanItem] = []
    if plan is not None:
        kept = [i for i in plan.items if i.completed]
        for i in list(plan.items):
            if not i.completed:
                plan.items.remove(i)
        db.flush()
    already_done = sum(i.minutes for i in kept)

    rate = completion_rate(db, sid)
    budget = max(0, available - already_done)
    notice: str | None = None
    if rate is not None and rate < LOW_COMPLETION and budget > 0:
        budget = int(budget * LIGHTER_LOAD // 5 * 5)
        notice = f"أنجزت {round(rate * 100)}% من خططك في آخر أسبوع، فخففنا خطة اليوم لتكون واقعية."

    # Rank as of now (for today) or as of 08:00 on a future day.
    as_of = now_local() if plan_date == today else datetime.combine(plan_date, time(8, 0))
    kept_ids = {i.task_id for i in kept}
    ranked = [p for p in schedulable(rank_tasks(db, sid, as_of)) if p.task_id not in kept_ids]

    source = "rules"
    summary, tips, drafts = "", [], []
    if budget >= 15 and ranked:
        if req.use_ai and ai_service.is_configured():
            try:
                summary, tips, drafts = ai_service.generate_ai_plan(
                    student.full_name.split()[0], student.major, plan_date.isoformat(), budget,
                    ranked, course_averages(db, sid), rate,
                )
                source = "ai"
            except ai_service.AIError as e:
                log.warning("AI planning failed, using rules: %s", e)
                notice = "تعذّر الوصول إلى الذكاء الاصطناعي، فبُنيت الخطة بخوارزمية الأولويات."
        elif req.use_ai:
            notice = notice or "الذكاء الاصطناعي غير مفعّل على الخادم، فبُنيت الخطة بخوارزمية الأولويات."
        if source == "rules":
            drafts = build_rule_plan(ranked, budget)
            summary, tips = rule_summary(drafts, ranked, budget)
            if kept and drafts:
                summary = f"أنجزت {len(kept)} من جلسات اليوم. " + summary
    elif available == 0:
        summary = "اليوم يوم راحة حسب جدولك. استمتع به!"
    elif not ranked:
        summary = "لا توجد مهام تحتاج وقتاً اليوم. أحسنت!" if kept else rule_summary([], [], budget)[0]
    else:
        summary = "أنهيت كل الوقت المخطط لليوم. أحسنت!"

    if plan is None:
        plan = StudyPlan(student_id=sid, plan_date=plan_date)
        db.add(plan)
    plan.available_minutes = available
    plan.source = source
    plan.summary = summary
    plan.tips = json.dumps(tips, ensure_ascii=False)
    plan.notice = notice

    for pos, item in enumerate(sorted(kept, key=lambda x: x.position)):
        item.position = pos
    start = len(kept)
    for offset, d in enumerate(drafts):
        plan.items.append(PlanItem(task_id=d.task_id, position=start + offset, minutes=d.minutes, reason=d.reason))

    db.commit()
    db.refresh(plan)
    return to_out(plan)


def set_item_completed(db: Session, student_id: str, item_id: int, completed: bool) -> PlanOut:
    item = (
        db.query(PlanItem)
        .join(StudyPlan)
        .filter(PlanItem.id == item_id, StudyPlan.student_id == student_id)
        .first()
    )
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Plan item not found")

    task: Task = item.task
    if completed and not item.completed:
        gained = min(100 - task.progress, 100 * item.minutes / task.estimated_minutes)
        item.progress_added = gained
        task.progress = min(100, round(task.progress + gained))
        item.completed = True
    elif not completed and item.completed:
        task.progress = max(0, round(task.progress - item.progress_added))
        if task.status == "done" and task.progress < 100:
            task.status = "in_progress"
        item.progress_added = 0
        item.completed = False
    _sync_status(task)
    db.commit()
    db.refresh(item.plan)
    return to_out(item.plan)
