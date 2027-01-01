from sqlalchemy.orm import Session, joinedload

from app.models.task import Task
from app.schemas.task import TaskCreate, TaskUpdate, TaskOut
from app.services.common import get_owned_or_404
from app.services.course_service import get_course


def to_out(task: Task) -> TaskOut:
    out = TaskOut.model_validate(task)
    out.course_name = task.course.name if task.course else None
    out.course_color = task.course.color if task.course else None
    return out


def _sync_status(task: Task) -> None:
    """Keep status and progress consistent so the planner never schedules finished work."""
    if task.progress >= 100:
        task.progress = 100
        task.status = "done"
    elif task.status == "done" and task.progress < 100:
        task.progress = 100
    elif task.progress > 0 and task.status == "pending":
        task.status = "in_progress"


def list_tasks(
    db: Session, student_id: str, course_id: int | None = None, status: str | None = None
) -> list[Task]:
    q = db.query(Task).options(joinedload(Task.course)).filter(Task.student_id == student_id)
    if course_id is not None:
        q = q.filter(Task.course_id == course_id)
    if status is not None:
        q = q.filter(Task.status == status)
    return q.order_by(Task.due_date).all()


def get_task(db: Session, student_id: str, task_id: int) -> Task:
    return get_owned_or_404(db, Task, task_id, student_id, "Task")


def create_task(db: Session, student_id: str, data: TaskCreate) -> Task:
    get_course(db, student_id, data.course_id)  # 404 if the course isn't this student's
    task = Task(student_id=student_id, **data.model_dump())
    _sync_status(task)
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def update_task(db: Session, student_id: str, task_id: int, data: TaskUpdate) -> Task:
    task = get_task(db, student_id, task_id)
    changes = data.model_dump(exclude_unset=True)
    if "course_id" in changes:
        get_course(db, student_id, changes["course_id"])
    for field, value in changes.items():
        setattr(task, field, value)
    if changes.get("status") in ("pending", "in_progress") and "progress" not in changes and task.progress >= 100:
        task.progress = 90  # re-opening a finished task
    _sync_status(task)
    db.commit()
    db.refresh(task)
    return task


def delete_task(db: Session, student_id: str, task_id: int) -> None:
    task = get_task(db, student_id, task_id)
    db.delete(task)
    db.commit()
