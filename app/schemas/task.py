from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

TaskType = Literal["exam", "quiz", "assignment", "project", "reading"]
TaskStatus = Literal["pending", "in_progress", "done"]


class TaskCreate(BaseModel):
    course_id: int
    title: str = Field(min_length=1, max_length=200)
    task_type: TaskType = "assignment"
    due_date: datetime
    weight: float | None = Field(default=None, ge=0, le=100)
    estimated_minutes: int = Field(default=120, ge=10, le=6000)
    progress: int = Field(default=0, ge=0, le=100)
    notes: str | None = None


class TaskUpdate(BaseModel):
    course_id: int | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    task_type: TaskType | None = None
    due_date: datetime | None = None
    weight: float | None = Field(default=None, ge=0, le=100)
    estimated_minutes: int | None = Field(default=None, ge=10, le=6000)
    progress: int | None = Field(default=None, ge=0, le=100)
    status: TaskStatus | None = None
    notes: str | None = None


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_id: int
    title: str
    task_type: str
    due_date: datetime
    weight: float | None
    estimated_minutes: int
    progress: int
    status: str
    notes: str | None
    course_name: str | None = None
    course_color: str | None = None
