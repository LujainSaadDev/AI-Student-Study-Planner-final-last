"""
Rule-based daily scheduler.

Takes the ranked task list from priority_service and fills the student's
available minutes with study blocks. Used in two situations:
  1. as the planner when no AI key is configured (or the student turns AI off)
  2. as an automatic fallback when the AI is slow, down, or returns a bad plan
So the app always produces a sensible plan, even with no internet in a demo.
"""
from dataclasses import dataclass

from app.core.arabic import ar_minutes
from app.schemas.plan import PriorityOut

MIN_BLOCK = 15     # minutes - the absolute smallest block
MIN_NEW_TASK = 25  # a second/third task needs at least this, or the time goes to tasks already started
MAX_BLOCK = 60     # minutes per block on the first pass (focus span)
MAX_PER_TASK = 90  # minutes one task may take in a single day
MAX_ITEMS = 6


@dataclass
class DraftItem:
    task_id: int
    minutes: int
    reason: str


def _round_to(minutes: float, step: int = 15) -> int:
    return int(max(step, round(minutes / step) * step))


def schedulable(ranked: list[PriorityOut]) -> list[PriorityOut]:
    """You can still submit a late assignment, but you can't study for an exam that already happened."""
    return [p for p in ranked if not (p.overdue and p.task_type in ("exam", "quiz"))]


def build_rule_plan(ranked: list[PriorityOut], budget: int) -> list[DraftItem]:
    items: dict[int, DraftItem] = {}
    left = budget
    candidates = schedulable(ranked)

    # pass 1: one focused block for each task, in priority order
    for p in candidates:
        if left < MIN_BLOCK or len(items) >= MAX_ITEMS:
            break
        block = min(_round_to(min(p.remaining_minutes, MAX_BLOCK)), (left // 15) * 15)
        if block < (MIN_NEW_TASK if items else MIN_BLOCK):
            break
        items[p.task_id] = DraftItem(p.task_id, block, p.explanation)
        left -= block

    # pass 2: spare time goes to the top tasks that still have work left
    for p in candidates:
        if left < 5:
            break
        item = items.get(p.task_id)
        if item is None:
            continue
        still_needed = p.remaining_minutes - item.minutes
        room = MAX_PER_TASK - item.minutes
        extra = min(still_needed, room, left)
        extra = (extra // 5) * 5
        if extra >= 5:
            item.minutes += extra
            left -= extra

    return list(items.values())


TYPE_TIPS = {
    "exam": "للاختبار: حل أسئلة سابقة أو اختبر نفسك بدون النظر للملخص، فالاسترجاع يثبت المعلومة أكثر من إعادة القراءة.",
    "quiz": "للكويز: راجع آخر محاضرتين واكتب أهم 5 نقاط من الذاكرة ثم صحّحها.",
    "assignment": "للواجب: ابدأ بالجزء الأصعب وأنت في أعلى تركيزك، واترك التنسيق للنهاية.",
    "project": "للمشروع: حدّد قبل أن تبدأ ما الذي ستسلّمه نهاية هذه الجلسة بالضبط.",
    "reading": "للقراءة: اقرأ العناوين أولاً، ثم اكتب سؤالاً لكل قسم وأجب عنه بعد القراءة.",
}


def rule_summary(items: list[DraftItem], ranked: list[PriorityOut], budget: int) -> tuple[str, list[str]]:
    if not items:
        return "لا توجد مهام مفتوحة اليوم. أضف مهامك ومواعيدها ليبني لك المخطط جدولك.", []
    total = sum(i.minutes for i in items)
    top = next(p for p in ranked if p.task_id == items[0].task_id)
    count = "مهمة واحدة" if len(items) == 1 else "مهمتين" if len(items) == 2 else f"{len(items)} مهام"
    summary = f"خطة اليوم: {ar_minutes(total)} موزعة على {count}. ابدأ بـ«{top.title}» لأنها الأعلى أولوية."
    tips = []
    planned_types = [next(p.task_type for p in ranked if p.task_id == i.task_id) for i in items]
    for ttype in dict.fromkeys(planned_types):
        if ttype in TYPE_TIPS and len(tips) < 2:
            tips.append(TYPE_TIPS[ttype])
    risky = [p for p in ranked if p.at_risk and not p.overdue]
    if risky:
        tips.append(f"«{risky[0].title}» تحتاج وقتاً أكثر من المتاح قبل موعدها. زد وقت دراستك هذا الأسبوع أو ابدأ بها مبكراً.")
    tips.append("خذ استراحة 5 دقائق بين كل جلسة والتي بعدها.")
    return summary, tips
