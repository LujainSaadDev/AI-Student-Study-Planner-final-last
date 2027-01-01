"""/api/courses - Module 2 (courses)."""
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.security import get_current_student
from app.database import get_db
from app.models.student import Student
from app.schemas.course import CourseCreate, CourseOut, CourseUpdate
from app.services import course_service

router = APIRouter(prefix="/api/courses", tags=["courses"])


@router.get("", response_model=list[CourseOut])
def list_courses(current: Student = Depends(get_current_student), db: Session = Depends(get_db)):
    return course_service.list_courses(db, current.student_id)


@router.post("", response_model=CourseOut, status_code=status.HTTP_201_CREATED)
def create_course(data: CourseCreate, current: Student = Depends(get_current_student),
                  db: Session = Depends(get_db)):
    return course_service.create_course(db, current.student_id, data)


@router.get("/{course_id}", response_model=CourseOut)
def get_course(course_id: int, current: Student = Depends(get_current_student), db: Session = Depends(get_db)):
    return course_service.get_course(db, current.student_id, course_id)


@router.put("/{course_id}", response_model=CourseOut)
def update_course(course_id: int, data: CourseUpdate, current: Student = Depends(get_current_student),
                  db: Session = Depends(get_db)):
    return course_service.update_course(db, current.student_id, course_id, data)


@router.delete("/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_course(course_id: int, current: Student = Depends(get_current_student), db: Session = Depends(get_db)):
    course_service.delete_course(db, current.student_id, course_id)
