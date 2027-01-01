from pydantic import BaseModel, Field


class DayAvailability(BaseModel):
    weekday: int = Field(ge=0, le=6, description="0 = Monday ... 6 = Sunday")
    minutes: int = Field(ge=0, le=960)


class WeekAvailability(BaseModel):
    days: list[DayAvailability]
