"""
Module 5 - AI integration (Google Gemini).

The AI does NOT see raw guesses - it receives the ranked tasks, their priority
scores, the student's grades, how much of past plans they actually finished,
and the minutes available today. It then builds the day's schedule and writes
a short reason per block plus practical tips.

Everything the AI returns is validated before it is saved: unknown task ids
are dropped, block lengths are clamped, and the total is cut to the time the
student has. If anything goes wrong, AIError is raised and planning_service
falls back to the rule-based scheduler.
"""
import json
import logging
import re

import httpx

from app.config import settings
from app.schemas.plan import PriorityOut
from app.services.scheduler_service import DraftItem, MIN_BLOCK, MAX_ITEMS

log = logging.getLogger(__name__)

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class AIError(Exception):
    pass


def is_configured() -> bool:
    return bool(settings.GEMINI_API_KEY.strip())


SYSTEM_PROMPT = """You are an academic study planner for university students.
You receive a student's open tasks, already ranked by a priority score computed from
deadline urgency, grade weight, the student's weakness in the course, and time pressure.
Build a realistic study plan for ONE day.

Rules:
- Use only task_id values from the list you are given.
- The total minutes must not exceed available_minutes.
- Each block is between 15 and 90 minutes, in multiples of 5.
- At most 6 blocks, one block per task.
- Follow the priority order in general, but you may reorder for better learning:
  put the most demanding task first while the student is fresh, and avoid putting
  two blocks of the same course next to each other when there is a choice.
- Never give a task more minutes than its remaining_minutes.
- Tasks flagged at_risk need attention today; mention it in their reason.
- If completion_rate is low, the student is over-planning: keep the plan lighter and
  say so kindly in the summary.
- Each reason is one short sentence that cites the real data (deadline, weight, grade level).
- Tips: 2 or 3 concrete, specific study tips for TODAY's tasks (techniques, not motivation).
- Write summary, reasons and tips in {language}.

Respond with JSON only, exactly in this shape:
{{"summary": "...", "items": [{{"task_id": 1, "minutes": 60, "reason": "..."}}], "tips": ["..."]}}"""


def build_payload(student_name: str, major: str | None, plan_date: str, budget: int,
                  ranked: list[PriorityOut], averages: dict[int, float],
                  completion_rate: float | None) -> dict:
    return {
        "student": {"name": student_name, "major": major},
        "date": plan_date,
        "available_minutes": budget,
        "completion_rate_last_7_days": completion_rate,
        "course_average_grades_percent": {
            p.course_name: averages.get(p.course_id) for p in ranked
        },
        "tasks_ranked": [
            {
                "task_id": p.task_id,
                "title": p.title,
                "course": p.course_name,
                "type": p.task_type,
                "due": p.due_date.strftime("%Y-%m-%d %H:%M"),
                "days_left": p.days_left,
                "progress_percent": p.progress,
                "remaining_minutes": p.remaining_minutes,
                "priority_score": p.score,
                "at_risk": p.at_risk,
                "why_ranked": p.explanation,
            }
            for p in ranked[:12]
        ],
    }


def call_gemini(system: str, user_json: dict) -> str:
    """Raw call to Gemini. Kept tiny and separate so tests can replace it."""
    url = GEMINI_URL.format(model=settings.GEMINI_MODEL)
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": json.dumps(user_json, ensure_ascii=False)}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4},
    }
    try:
        r = httpx.post(
            url,
            json=body,
            headers={"x-goog-api-key": settings.GEMINI_API_KEY},
            timeout=settings.AI_TIMEOUT_SECONDS,
        )
        r.raise_for_status()
        data = r.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except (httpx.HTTPError, KeyError, IndexError, ValueError) as e:
        raise AIError(f"Gemini request failed: {e}") from e


def parse_and_validate(text: str, ranked: list[PriorityOut], budget: int
                       ) -> tuple[str, list[str], list[DraftItem]]:
    cleaned = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as e:
        raise AIError("AI did not return valid JSON") from e
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise AIError("AI response has no items list")

    by_id = {p.task_id: p for p in ranked}
    items: list[DraftItem] = []
    seen: set[int] = set()
    used = 0
    for raw in data["items"]:
        if not isinstance(raw, dict):
            continue
        try:
            tid = int(raw.get("task_id"))
            minutes = int(raw.get("minutes"))
        except (TypeError, ValueError):
            continue
        if tid not in by_id or tid in seen:
            continue  # invented or duplicated task - ignore
        cap = min(90, by_id[tid].remaining_minutes + 10)
        minutes = max(MIN_BLOCK, min(minutes, cap))
        minutes = int(round(minutes / 5) * 5)
        if used + minutes > budget:
            minutes = ((budget - used) // 5) * 5
            if minutes < MIN_BLOCK:
                break
        reason = str(raw.get("reason") or by_id[tid].explanation)[:300]
        items.append(DraftItem(tid, minutes, reason))
        seen.add(tid)
        used += minutes
        if len(items) >= MAX_ITEMS:
            break

    if not items:
        raise AIError("AI plan had no usable items")
    summary = str(data.get("summary") or "")[:600]
    tips = [str(t)[:300] for t in data.get("tips", []) if isinstance(t, (str, int, float))][:3]
    return summary, tips, items


def generate_ai_plan(student_name: str, major: str | None, plan_date: str, budget: int,
                     ranked: list[PriorityOut], averages: dict[int, float],
                     completion_rate: float | None) -> tuple[str, list[str], list[DraftItem]]:
    if not is_configured():
        raise AIError("GEMINI_API_KEY is not set")
    language = "Arabic" if settings.AI_LANGUAGE == "ar" else "English"
    payload = build_payload(student_name, major, plan_date, budget, ranked, averages, completion_rate)
    text = call_gemini(SYSTEM_PROMPT.format(language=language), payload)
    return parse_and_validate(text, ranked, budget)
