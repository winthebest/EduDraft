"""Xuất giáo án: DOCX đơn + bộ ZIP (giáo án + phiếu HS + đáp án GV) (mục 9)."""

from __future__ import annotations

import io
import zipfile

from fastapi import APIRouter, HTTPException, Response, status

from src.api.deps import DbDep, UserDep
from src.api.lesson.common import build_context, get_readable, to_out
from src.models.schemas import ProjectOut
from src.services.export_docx import build_docx, build_student_docx, build_teacher_docx
from src.storage import repositories

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("/{project_id}/export.docx")
async def export_docx(project_id: int, db: DbDep, user: UserDep) -> Response:
    """Xuất giáo án ra file .docx (CV 5512) để tải; chủ sở hữu -> đánh dấu đã xuất."""
    project, access = get_readable(db, project_id, user)
    draft = repositories.get_draft(db, project_id)
    if draft is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chưa có draft để export.",
        )
    data = build_docx(build_context(project), draft.content_json, draft.checklist_json)
    if access == "owner":
        repositories.update_project(db, project, {"status": "exported"})

    filename = f"giao_an_{project_id}.docx"
    return Response(
        content=data,
        media_type=("application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{project_id}/export-bundle.zip")
async def export_bundle(project_id: int, db: DbDep, user: UserDep) -> Response:
    """Bước 10 (flow) — xuất TRỌN BỘ dạng ZIP: giáo án + phiếu bản HS + đáp án bản GV.

    Đóng gói nhiều artifact để GV tải 1 lần. Chuyển stage -> exported.
    """
    project, access = get_readable(db, project_id, user)
    draft = repositories.get_draft(db, project_id)
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chưa có draft để export.")
    context = build_context(project)
    content = draft.content_json or {}
    artifacts = {
        f"giao_an_{project_id}.docx": build_docx(context, content, draft.checklist_json),
        "phieu_hoc_sinh.docx": build_student_docx(context, content),
        "dap_an_giao_vien.docx": build_teacher_docx(context, content),
    }

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in artifacts.items():
            zf.writestr(name, data)

    if access == "owner":
        updates = {"status": "exported"}
        if project.stage != "exported":
            updates["stage"] = "exported"
        repositories.update_project(db, project, updates)

    return Response(
        content=buffer.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="giao_an_{project_id}_bo.zip"'},
    )


@router.post("/{project_id}/mark-exported", response_model=ProjectOut)
async def mark_exported(project_id: int, db: DbDep, user: UserDep) -> ProjectOut:
    """Đánh dấu đã xuất — dùng cho xuất PDF ở trình duyệt (window.print()).

    PDF in phía client nên backend KHÔNG có bước tải để tự set 'exported' như
    export.docx / export-bundle. Frontend gọi endpoint này (lạc quan) ngay sau khi
    mở hộp thoại in để bước cuối tích xanh + status/stage lên 'exported' và giữ được
    qua tải lại trang. Chỉ chủ sở hữu mới đổi; người được chia sẻ chỉ nhận lại
    trạng thái hiện tại (no-op).
    """
    project, access = get_readable(db, project_id, user)
    if access == "owner":
        updates = {"status": "exported"}
        if project.stage != "exported":
            updates["stage"] = "exported"
        repositories.update_project(db, project, updates)
    return to_out(db, project, access=access)
