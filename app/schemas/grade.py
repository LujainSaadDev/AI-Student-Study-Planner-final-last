from datetime import date

from pydantic import BaseModel, ConfigDict, Field, model_validator


class GradeCreate(BaseModel):
    course_id: int
    title: str = Field(min_length=1, max_length=200)
    score: float = Field(ge=0)
    max_score: float = Field(default=100, gt=0)
    taken_on: date | None = None

    @model_validator(mode="after")
    def score_not_above_max(self):
        if self.score > self.max_score:
            raise ValueError("score cannot be greater than max_score")
        return self


class GradeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_id: int
    title: str
    score: float
    max_score: float
    taken_on: date | None


class CoursePerformance(BaseModel):
    course_id: int
    course_name: str
    color: str
    average_percent: float | None     # None = no grades yet
    grades_count: int
    open_tasks: int
    minutes_planned_7d: int
    minutes_done_7d: int


class PerformanceSummary(BaseModel):
    courses: list[CoursePerformance]
    completion_rate_7d: float | None  # share of planned minutes actually done
    minutes_done_7d: int
    streak_days: int                  # consecutive days with at least one finished block
    open_tasks: int
    overdue_tasks: int
    at_risk_tasks: int
