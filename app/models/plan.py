"""Generated daily study plans and their items (Module 4 - planning / Module 5 - ai)."""
from sqlalchemy import (
    Column, Integer, String, Date, DateTime, ForeignKey, Text, Boolean, Float, UniqueConstraint, func,
)
from sqlalchemy.orm import relationship

from app.database import Base


class StudyPlan(Base):
    __tablename__ = "study_plans"
    __table_args__ = (UniqueConstraint("student_id", "plan_date", name="uq_plan_day"),)

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(String(20), ForeignKey("students.student_id"), index=True, nullable=False)
    plan_date = Column(Date, nullable=False)
    available_minutes = Column(Integer, nullable=False)
    source = Column(String(10), nullable=False, default="rules")   # "ai" or "rules"
    summary = Column(Text, nullable=True)
    tips = Column(Text, nullable=True)                              # JSON list of strings
    notice = Column(Text, nullable=True)                            # e.g. "plan made lighter because..."
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    items = relationship(
        "PlanItem", back_populates="plan", cascade="all, delete-orphan", order_by="PlanItem.position"
    )


class PlanItem(Base):
    __tablename__ = "plan_items"

    id = Column(Integer, primary_key=True, index=True)
    plan_id = Column(Integer, ForeignKey("study_plans.id", ondelete="CASCADE"), index=True, nullable=False)
    task_id = Column(Integer, ForeignKey("tasks.id", ondelete="CASCADE"), index=True, nullable=False)
    position = Column(Integer, nullable=False)
    minutes = Column(Integer, nullable=False)
    reason = Column(Text, nullable=True)
    completed = Column(Boolean, nullable=False, default=False)
    progress_added = Column(Float, nullable=False, default=0)  # so un-ticking restores task progress exactly

    plan = relationship("StudyPlan", back_populates="items")
    task = relationship("Task", back_populates="plan_items")
