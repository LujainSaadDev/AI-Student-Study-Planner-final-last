"""/api/performance - Module 6 (grades and progress analytics)."""
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.security import get_current_student
from app.database import get_db
from app.models.student import Student
from app.schemas.grade import GradeCreate, GradeOut, PerformanceSummary
from app.services import performance_service

router = APIRouter(prefix="/api/performance", tags=["performance"])


@router.get("/grades", response_model=list[GradeOut])
def list_grades(course_id: int | None = Query(default=None), current: Student = Depends(get_current_student),
                db: Session = Depends(get_db)):
    return performance_service.list_grades(db, current.student_id, course_id)


@router.post("/grades", response_model=GradeOut, status_code=status.HTTP_201_CREATED)
def create_grade(data: GradeCreate, current: Student = Depends(get_current_student), db: Session = Depends(get_db)):
    return performance_service.create_grade(db, current.student_id, data)


@router.delete("/grades/{grade_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_grade(grade_id: int, current: Student = Depends(get_current_student), db: Session = Depends(get_db)):
    performance_service.delete_grade(db, current.student_id, grade_id)


@router.get("/summary", response_model=PerformanceSummary)
def summary(current: Student = Depends(get_current_student), db: Session = Depends(get_db)):
    return performance_service.summary(db, current.student_id)
