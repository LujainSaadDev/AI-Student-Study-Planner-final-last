"""
/api/planning - Module 4 (planning): availability, priorities and daily plans.
"""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_current_student
from app.core.time import today_local
from app.database import get_db
from app.models.student import Student
from app.schemas.availability import WeekAvailability, DayAvailability
from app.schemas.plan import GeneratePlanRequest, PlanOut, PlanItemUpdate, PriorityOut
from app.services import availability_service, planning_service
from app.services.priority_service import rank_tasks

router = APIRouter(prefix="/api/planning", tags=["planning"])


@router.get("/availability", response_model=WeekAvailability)
def get_availability(current: Student = Depends(get_current_student), db: Session = Depends(get_db)):
    week = availability_service.get_week(db, current.student_id)
    return WeekAvailability(days=[DayAvailability(weekday=d, minutes=m) for d, m in week.items()])


@router.put("/availability", response_model=WeekAvailability)
def set_availability(data: WeekAvailability, current: Student = Depends(get_current_student),
                     db: Session = Depends(get_db)):
    week = availability_service.set_week(db, current.student_id, data)
    return WeekAvailability(days=[DayAvailability(weekday=d, minutes=m) for d, m in week.items()])


@router.get("/priorities", response_model=list[PriorityOut])
def priorities(current: Student = Depends(get_current_student), db: Session = Depends(get_db)):
    """Every open task with its priority score and the breakdown behind it."""
    return rank_tasks(db, current.student_id)


@router.post("/generate", response_model=PlanOut)
def generate(req: GeneratePlanRequest, current: Student = Depends(get_current_student),
             db: Session = Depends(get_db)):
    return planning_service.generate_plan(db, current, req)


@router.get("/today", response_model=PlanOut | None)
def today(current: Student = Depends(get_current_student), db: Session = Depends(get_db)):
    plan = planning_service.get_plan(db, current.student_id, today_local())
    return planning_service.to_out(plan) if plan else None


@router.get("/day/{plan_date}", response_model=PlanOut)
def by_date(plan_date: date, current: Student = Depends(get_current_student), db: Session = Depends(get_db)):
    plan = planning_service.get_plan(db, current.student_id, plan_date)
    if plan is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No plan for this day")
    return planning_service.to_out(plan)


@router.patch("/items/{item_id}", response_model=PlanOut)
def update_item(item_id: int, data: PlanItemUpdate, current: Student = Depends(get_current_student),
                db: Session = Depends(get_db)):
    """Tick a study block as done (or undo). Moves the task's progress forward automatically."""
    return planning_service.set_item_completed(db, current.student_id, item_id, data.completed)
