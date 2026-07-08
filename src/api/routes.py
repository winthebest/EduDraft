"""Gộp các router con dưới prefix /api/v1 (mục 9)."""

from fastapi import APIRouter

from src.api import (
    admin_routes,
    auth_routes,
    document_routes,
    group_routes,
    lesson,
    message_routes,
    template_routes,
)
from src.config import get_settings

router = APIRouter()
router.include_router(auth_routes.router)
router.include_router(admin_routes.router)
router.include_router(group_routes.router)
router.include_router(lesson.router)
router.include_router(template_routes.router)
router.include_router(document_routes.router)
router.include_router(message_routes.router)


@router.get("/status", tags=["meta"])
async def status() -> dict:
    """Trạng thái API + cấu hình model/LLM (health chi tiết cho FE)."""
    s = get_settings()
    return {
        "status": "ready",
        "app": s.app_name,
        "model": s.resolved_model,
        "llm_available": s.llm_available,
    }
