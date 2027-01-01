"""Small helpers shared by every module's service layer."""
from fastapi import HTTPException, status
from sqlalchemy.orm import Session


def get_owned_or_404(db: Session, model, obj_id: int, student_id: str, label: str = "Item"):
    """Load a row by id, but only if it belongs to this student - never leak other students' data."""
    obj = db.query(model).filter(model.id == obj_id, model.student_id == student_id).first()
    if obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{label} not found")
    return obj
