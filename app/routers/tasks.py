"""/api/tasks - Module 3 (tasks: exams, quizzes, assignments, projects, reading)."""
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.security import get_current_student
from app.database import get_db
from app.models.student import Student
from app.schemas.task import TaskCreate, TaskOut, TaskUpdate, TaskStatus
from app.services import task_service

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.get("", response_model=list[TaskOut])
def list_tasks(
    course_id: int | None = Query(default=None),
    status_filter: TaskStatus | None = Query(default=None, alias="status"),
    current: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    tasks = task_service.list_tasks(db, current.student_id, course_id, status_filter)
    return [task_service.to_out(t) for t in tasks]


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(data: TaskCreate, current: Student = Depends(get_current_student), db: Session = Depends(get_db)):
    return task_service.to_out(task_service.create_task(db, current.student_id, data))


@router.get("/{task_id}", response_model=TaskOut)
def get_task(task_id: int, current: Student = Depends(get_current_student), db: Session = Depends(get_db)):
    return task_service.to_out(task_service.get_task(db, current.student_id, task_id))


@router.put("/{task_id}", response_model=TaskOut)
def update_task(task_id: int, data: TaskUpdate, current: Student = Depends(get_current_student),
                db: Session = Depends(get_db)):
    return task_service.to_out(task_service.update_task(db, current.student_id, task_id, data))


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: int, current: Student = Depends(get_current_student), db: Session = Depends(get_db)):
    task_service.delete_task(db, current.student_id, task_id)
