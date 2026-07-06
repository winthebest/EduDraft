"""Helper + hằng dùng chung cho các sub-router lesson (CRUD/documents/flow/generate/export).

Tách khỏi lesson_routes.py (trước ~1000 dòng) để mỗi nhóm endpoint nằm 1 file dễ đọc.
"""

from __future__ import annotations

import logging

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from src.config import get_settings
from src.models.db_models import LessonProject, User
from src.models.schemas import STAGE_ORDER, ProjectOut
from src.services.retrieval import retrieve_documents
from src.storage import repositories

logger = logging.getLogger("edudraft.lesson")


def retrieve_or_degrade(documents: list[dict], context: dict) -> list[dict]:
    """Lấy nguồn RAG cho các bước sinh nội dung; RAG là phụ trợ nên lỗi -> degrade, không 500.

    Voyage hết quota / vector store lỗi / cache nguội embed fail... KHÔNG được biến một lượt
    sinh thành 500. Nuốt lỗi, log cảnh báo, trả [] -> generator sinh không kèm trích dẫn.
    Cùng tinh thần với node ``retrieve`` trong graph (lesson_nodes). Gọi trong threadpool ở
    các handler async vì retrieve blocking (embed/query).
    """
    try:
        return retrieve_documents(documents, context, top_k=get_settings().rag_top_k)
    except Exception as exc:  # noqa: BLE001 - RAG hỏng không nên làm gãy lượt sinh
        logger.warning("RAG retrieve lỗi, sinh không kèm nguồn: %s", exc, exc_info=True)
        return []


def to_out(db: Session, project: LessonProject, *, access: str = "owner", owner_name: str = "") -> ProjectOut:
    """ORM project -> ProjectOut (kèm cờ has_draft, quyền truy cập, tên chủ sở hữu)."""
    out = ProjectOut.model_validate(project)
    out.has_draft = repositories.get_draft(db, project.id) is not None
    out.access = access
    out.owner_name = owner_name
    return out


def build_context(project: LessonProject) -> dict:
    """Gom metadata project thành context truyền cho generator/xuất bản."""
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


def get_owned(db: Session, project_id: int, user: User) -> LessonProject:
    """Project user SỞ HỮU hoặc 404 — dùng cho các endpoint GHI (người được chia sẻ không qua)."""
    project = repositories.get_project(db, project_id, user.id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy project")
    return project


def get_readable(db: Session, project_id: int, user: User) -> tuple[LessonProject, str]:
    """Project + quyền: 'owner' nếu sở hữu, hoặc role chia sẻ ('viewer'). Không có quyền -> 404.

    3 nguồn quyền đọc: sở hữu > chia sẻ 1-1 (LessonShare) > bài trong tổ chuyên môn mà
    user là thành viên (group_lessons — luôn 'viewer'). Dùng cho các endpoint CHỈ ĐỌC
    (xem/tải); endpoint ghi vẫn dùng get_owned -> người được chia sẻ không sửa được.
    """
    project = repositories.get_project(db, project_id, user.id)
    if project is not None:
        return project, "owner"
    project = repositories.get_project_any(db, project_id)
    if project is not None:
        share = repositories.get_share_for_user(db, project_id, user.id)
        if share is not None:
            return project, share.role
        if repositories.lesson_in_user_groups(db, project_id, user.id):
            return project, "viewer"
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy project")


def set_stage(db: Session, project: LessonProject, target: str) -> None:
    """Chuyển stage trong flow: chỉ tiến 1 bước, cho phép lùi (GV quay lại sửa).

    Nhảy tiến >1 bước -> 409 (FLOW_TAO_GIAO_AN_PLAN.md §2). No-op nếu trùng stage hiện tại.
    """
    current = project.stage or "info"
    if target == current:
        return
    try:
        ci, ti = STAGE_ORDER.index(current), STAGE_ORDER.index(target)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Stage không hợp lệ: {target}") from exc
    if ti > ci + 1:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Không thể nhảy từ stage '{current}' sang '{target}'.",
        )
    repositories.update_project(db, project, {"stage": target})


def mark_draft_dirty(db: Session, project: LessonProject) -> None:
    """Nội dung đã đổi sau khi chốt/xuất -> đưa giáo án về trạng thái bản nháp."""
    if (project.status or "draft") != "draft":
        repositories.update_project(db, project, {"status": "draft"})


# Dùng chung cho User lookup ở vài endpoint (shared-with-me, shares).
__all__ = [
    "User",
    "build_context",
    "get_owned",
    "get_readable",
    "logger",
    "mark_draft_dirty",
    "retrieve_or_degrade",
    "set_stage",
    "to_out",
]
