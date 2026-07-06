"""FR-16 — Endpoint thư viện template giáo án (CV 5512)."""

from __future__ import annotations

from fastapi import APIRouter

from src.api.deps import UserDep
from src.models.schemas import LessonTemplate
from src.services import templates

router = APIRouter(prefix="/templates", tags=["templates"])


@router.get("", response_model=list[LessonTemplate])
async def list_templates(user: UserDep) -> list[LessonTemplate]:
    """Danh sách khung giáo án có sẵn (mặc định CV 5512)."""
    return templates.list_templates()
