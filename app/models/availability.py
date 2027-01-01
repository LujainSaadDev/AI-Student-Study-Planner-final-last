"""How many minutes the student can study on each weekday (part of Module 4 - planning)."""
from sqlalchemy import Column, Integer, String, ForeignKey, UniqueConstraint

from app.database import Base


class Availability(Base):
    __tablename__ = "availability"
    __table_args__ = (UniqueConstraint("student_id", "weekday", name="uq_availability_day"),)

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(String(20), ForeignKey("students.student_id"), index=True, nullable=False)
    weekday = Column(Integer, nullable=False)   # Python convention: 0 = Monday ... 6 = Sunday
    minutes = Column(Integer, nullable=False, default=120)
