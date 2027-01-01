from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CourseBase(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    code: str | None = Field(default=None, max_length=30)
    credit_hours: int = Field(default=3, ge=0, le=12)
    difficulty: int = Field(default=3, ge=1, le=5)
    color: str = Field(default="#3A6FD8", pattern=r"^#[0-9A-Fa-f]{6}$")


class CourseCreate(CourseBase):
    pass


class CourseUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    code: str | None = Field(default=None, max_length=30)
    credit_hours: int | None = Field(default=None, ge=0, le=12)
    difficulty: int | None = Field(default=None, ge=1, le=5)
    color: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")


class CourseOut(CourseBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime | None = None
