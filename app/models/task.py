"""Exams, quizzes, assignments, projects and reading tasks (Module 3 - tasks)."""
from sqlalchemy import Column, Integer, String, DateTime, Float, ForeignKey, Text, func
from sqlalchemy.orm import relationship

from app.database import Base

TASK_TYPES = ("exam", "quiz", "assignment", "project", "reading")
TASK_STATUSES = ("pending", "in_progress", "done")


class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(String(20), ForeignKey("students.student_id"), index=True, nullable=False)
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"), index=True, nullable=False)
    title = Column(String(200), nullable=False)
    task_type = Column(String(20), nullable=False, default="assignment")
    due_date = Column(DateTime, nullable=False)                  # local time, see app/core/time.py
    weight = Column(Float, nullable=True)                        # % of the course grade, 0..100
    estimated_minutes = Column(Integer, nullable=False, default=120)  # total effort the student expects
    progress = Column(Integer, nullable=False, default=0)        # 0..100
    status = Column(String(20), nullable=False, default="pending")
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    course = relationship("Course", back_populates="tasks")
    plan_items = relationship("PlanItem", back_populates="task", cascade="all, delete-orphan")
