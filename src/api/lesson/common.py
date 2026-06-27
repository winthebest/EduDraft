"""Helper + hằng dùng chung cho các sub-router lesson (CRUD/documents/flow/generate/export).

Tách khỏi lesson_routes.py (trước ~1000 dòng) để mỗi nhóm endpoint nằm 1 file dễ đọc.
"""
from __future__ import annotations

import logging

from fastapi import HTTPException, status

from src.models.db_models import LessonProject, User
from src.models.schemas import STAGE_ORDER, ProjectOut
from src.storage import repositories

logger = logging.getLogger("edudraft.lesson")


def to_out(
    db, project: LessonProject, *, access: str = "owner", owner_name: str = ""
) -> ProjectOut:
    out = ProjectOut.model_validate(project)
    out.has_draft = repositories.get_draft(db, project.id) is not None
    out.access = access
    out.owner_name = owner_name
    return out


def build_context(project: LessonProject) -> dict:
    return {
        "title": project.title,
        "subject": project.subject,
        "grade_level": project.grade_level,
        "duration_minutes": project.duration_minutes,
        "unit_topic": project.unit_topic,
        "textbook_series": project.textbook_series,
        "lesson_name": project.lesson_name,
        "num_periods": project.num_periods,
        "template_id": project.template_id,
        "lesson_type": project.lesson_type,
        "student_level": project.student_level,
        "objectives": project.objectives or [],
        "key_concepts": project.key_concepts or [],
        "classroom_context": project.classroom_context or {},
        "available_materials": project.available_materials or [],
        "safety_constraints": project.safety_constraints or "",
        "output_options": project.output_options or [],
    }


def get_owned(db, project_id: int, user) -> LessonProject:
    project = repositories.get_project(db, project_id, user.id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy project")
    return project


def get_readable(db, project_id: int, user) -> tuple[LessonProject, str]:
    """Project + quyền: 'owner' nếu sở hữu, hoặc role chia sẻ ('viewer'). Không có quyền -> 404.

    Dùng cho các endpoint CHỈ ĐỌC (xem/ tải) để người được chia sẻ cũng truy cập được.
    Các endpoint ghi vẫn dùng get_owned -> người được chia sẻ không sửa được.
    """
    project = repositories.get_project(db, project_id, user.id)
    if project is not None:
        return project, "owner"
    project = repositories.get_project_any(db, project_id)
    if project is not None:
        share = repositories.get_share_for_user(db, project_id, user.id)
        if share is not None:
            return project, share.role
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy project"
    )


def set_stage(db, project: LessonProject, target: str) -> None:
    """Chuyển stage trong flow: chỉ tiến 1 bước, cho phép lùi (GV quay lại sửa).

    Nhảy tiến >1 bước -> 409 (FLOW_TAO_GIAO_AN_PLAN.md §2). No-op nếu trùng stage hiện tại.
    """
    current = project.stage or "info"
    if target == current:
        return
    try:
        ci, ti = STAGE_ORDER.index(current), STAGE_ORDER.index(target)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=f"Stage không hợp lệ: {target}"
        ) from exc
    if ti > ci + 1:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Không thể nhảy từ stage '{current}' sang '{target}'.",
        )
    repositories.update_project(db, project, {"stage": target})


# Dùng chung cho User lookup ở vài endpoint (shared-with-me, shares).
__all__ = [
    "User",
    "build_context",
    "get_owned",
    "get_readable",
    "logger",
    "set_stage",
    "to_out",
]
