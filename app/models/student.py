"""
Student model — the root entity every other module hangs off of.
Person 2 (courses), Person 3 (tasks), Person 4 (planning), Person 6
(performance) should all add a `student_id = Column(String(20), ForeignKey("students.student_id"))`
to their own tables, exactly like this one is the source of truth for it.
"""
from sqlalchemy import Column, Integer, String, DateTime, func

from app.database import Base


class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(String(20), unique=True, index=True, nullable=False)  # e.g. university ID
    full_name = Column(String(120), nullable=False)
    email = Column(String(120), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    major = Column(String(120), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
