from sqlalchemy.orm import Session

from app.models.course import Course
from app.schemas.course import CourseCreate, CourseUpdate
from app.services.common import get_owned_or_404


def list_courses(db: Session, student_id: str) -> list[Course]:
    return db.query(Course).filter(Course.student_id == student_id).order_by(Course.name).all()


def get_course(db: Session, student_id: str, course_id: int) -> Course:
    return get_owned_or_404(db, Course, course_id, student_id, "Course")


def create_course(db: Session, student_id: str, data: CourseCreate) -> Course:
    course = Course(student_id=student_id, **data.model_dump())
    db.add(course)
    db.commit()
    db.refresh(course)
    return course


def update_course(db: Session, student_id: str, course_id: int, data: CourseUpdate) -> Course:
    course = get_course(db, student_id, course_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(course, field, value)
    db.commit()
    db.refresh(course)
    return course


def delete_course(db: Session, student_id: str, course_id: int) -> None:
    course = get_course(db, student_id, course_id)
    db.delete(course)  # tasks and grades go with it (cascade in the model)
    db.commit()
