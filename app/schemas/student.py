from datetime import datetime

from pydantic import BaseModel, EmailStr, ConfigDict


class StudentCreate(BaseModel):
    student_id: str
    full_name: str
    email: EmailStr
    password: str
    major: str | None = None


class StudentLogin(BaseModel):
    email: EmailStr
    password: str


class StudentUpdate(BaseModel):
    full_name: str | None = None
    major: str | None = None


class StudentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: str
    full_name: str
    email: EmailStr
    major: str | None = None
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
