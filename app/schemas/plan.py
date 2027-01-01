from datetime import date, datetime

from pydantic import BaseModel, Field


class PriorityBreakdown(BaseModel):
    urgency: float
    importance: float
    weakness: float
    pressure: float


class PriorityOut(BaseModel):
    task_id: int
    title: str
    task_type: str
    course_id: int
    course_name: str
    course_color: str
    due_date: datetime
    days_left: float
    progress: int
    remaining_minutes: int
    available_minutes_until_due: int
    score: float
    breakdown: PriorityBreakdown
    overdue: bool
    at_risk: bool
    explanation: str


class GeneratePlanRequest(BaseModel):
    plan_date: date | None = None                       # default: today
    available_minutes: int | None = Field(default=None, ge=15, le=960)  # default: weekly availability
    use_ai: bool = True


class PlanItemOut(BaseModel):
    id: int
    position: int
    task_id: int
    task_title: str
    task_type: str
    course_name: str
    course_color: str
    minutes: int
    reason: str | None
    completed: bool


class PlanOut(BaseModel):
    id: int
    plan_date: date
    available_minutes: int
    planned_minutes: int
    source: str
    summary: str | None
    tips: list[str]
    items: list[PlanItemOut]
    notice: str | None = None   # e.g. why the AI was not used this time


class PlanItemUpdate(BaseModel):
    completed: bool
