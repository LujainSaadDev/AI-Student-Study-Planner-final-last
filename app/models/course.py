"""Courses the student is taking this semester (Module 2 - courses)."""
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship

from app.database import Base


class Course(Base):
    __tablename__ = "courses"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(String(20), ForeignKey("students.student_id"), index=True, nullable=False)
    name = Column(String(120), nullable=False)          # e.g. "قواعد البيانات"
    code = Column(String(30), nullable=True)            # e.g. "CPIT-240"
    credit_hours = Column(Integer, nullable=False, default=3)
    difficulty = Column(Integer, nullable=False, default=3)  # 1 (easy) .. 5 (hard), self-rated
    color = Column(String(9), nullable=False, default="#3A6FD8")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    tasks = relationship("Task", back_populates="course", cascade="all, delete-orphan")
    grades = relationship("Grade", back_populates="course", cascade="all, delete-orphan")
