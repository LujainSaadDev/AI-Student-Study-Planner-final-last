"""/api/ai - Module 5 (AI integration)."""
from fastapi import APIRouter, Depends

from app.config import settings
from app.core.security import get_current_student
from app.models.student import Student
from app.services import ai_service

router = APIRouter(prefix="/api/ai", tags=["ai"])


@router.get("/status")
def ai_status(current: Student = Depends(get_current_student)):
    """Lets the frontend show whether plans will be built by AI or by the rules engine."""
    return {
        "enabled": ai_service.is_configured(),
        "provider": "gemini",
        "model": settings.GEMINI_MODEL if ai_service.is_configured() else None,
    }
