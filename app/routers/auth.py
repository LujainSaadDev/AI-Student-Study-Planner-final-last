"""
/api/auth endpoints - Module 1 (Person 1).
This is the pattern every other module's router should copy:
one router file per module, mounted in main.py with its own prefix/tag.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.student import Student
from app.schemas.student import StudentCreate, StudentLogin, StudentOut, StudentUpdate, Token
from app.services.auth_service import register_student, authenticate_student, build_token_for
from app.core.security import get_current_student

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=StudentOut)
def register(data: StudentCreate, db: Session = Depends(get_db)):
    student = register_student(db, data)
    return student


@router.post("/login", response_model=Token)
def login(data: StudentLogin, db: Session = Depends(get_db)):
    student = authenticate_student(db, data.email, data.password)
    token = build_token_for(student)
    return Token(access_token=token)


@router.get("/me", response_model=StudentOut)
def read_me(current: Student = Depends(get_current_student)):
    return current


@router.put("/me", response_model=StudentOut)
def update_me(
    data: StudentUpdate,
    current: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    if data.full_name is not None:
        current.full_name = data.full_name
    if data.major is not None:
        current.major = data.major
    db.commit()
    db.refresh(current)
    return current
