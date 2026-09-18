"""
Business logic for registration / login, kept separate from the router
so it stays testable and reusable (e.g. from a future admin script).
"""
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password, create_access_token
from app.models.student import Student
from app.schemas.student import StudentCreate


def register_student(db: Session, data: StudentCreate) -> Student:
    existing = (
        db.query(Student)
        .filter((Student.email == data.email) | (Student.student_id == data.student_id))
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Student with this email or student_id already exists",
        )

    student = Student(
        student_id=data.student_id,
        full_name=data.full_name,
        email=data.email,
        password_hash=hash_password(data.password),
        major=data.major,
    )
    db.add(student)
    db.commit()
    db.refresh(student)
    return student


def authenticate_student(db: Session, email: str, password: str) -> Student:
    student = db.query(Student).filter(Student.email == email).first()
    if not student or not verify_password(password, student.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )
    return student


def build_token_for(student: Student) -> str:
    return create_access_token({"sub": student.student_id})
