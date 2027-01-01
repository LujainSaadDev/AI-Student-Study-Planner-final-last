"""Past results the student enters (Module 6 - performance)."""
from sqlalchemy import Column, Integer, String, Float, Date, ForeignKey, func, DateTime
from sqlalchemy.orm import relationship

from app.database import Base


class Grade(Base):
    __tablename__ = "grades"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(String(20), ForeignKey("students.student_id"), index=True, nullable=False)
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"), index=True, nullable=False)
    title = Column(String(200), nullable=False)      # e.g. "Quiz 1"
    score = Column(Float, nullable=False)
    max_score = Column(Float, nullable=False, default=100)
    taken_on = Column(Date, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    course = relationship("Course", back_populates="grades")
