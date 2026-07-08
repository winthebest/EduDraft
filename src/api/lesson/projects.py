"""Project CRUD + chia sẻ giáo án (mục 9)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Response, status

from src.api.deps import DbDep, UserDep
from src.api.lesson.common import User, get_owned, get_readable, to_out
from src.models.db_models import LessonShare
from src.models.schemas import (
    ProjectCreate,
    ProjectOut,
    ProjectUpdate,
    ShareCreate,
    ShareRow,
)
from src.services import guardrails
from src.services.retrieval import purge_project
from src.storage import repositories

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=list[ProjectOut])
async def list_projects(db: DbDep, user: UserDep) -> list[ProjectOut]:
    """Danh sách giáo án của user (mới cập nhật trước)."""
    return [to_out(db, p) for p in repositories.list_projects(db, user.id)]


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
async def create_project(payload: ProjectCreate, db: DbDep, user: UserDep) -> ProjectOut:
    """Tạo giáo án mới; chặn prompt-injection ở text giáo viên nhập."""
    data = payload.model_dump()
    data["classroom_context"] = payload.classroom_context.model_dump()
    guardrails.enforce_project_text(data)  # chặn prompt-injection ở text giáo viên nhập
    project = repositories.create_project(db, user.id, data)
    return to_out(db, project)


@router.get("/shared-with-me", response_model=list[ProjectOut])
async def shared_with_me(db: DbDep, user: UserDep) -> list[ProjectOut]:
    """Các giáo án người khác chia sẻ cho mình (chỉ xem)."""
    out: list[ProjectOut] = []
    for project, role in repositories.list_projects_shared_with(db, user.id):
        owner = db.get(User, project.owner_id)
        out.append(
            to_out(
                db,
                project,
                access=role,
                owner_name=(owner.display_name or owner.email) if owner else "",
            )
        )
    return out


@router.get("/{project_id}", response_model=ProjectOut)
async def get_project(project_id: int, db: DbDep, user: UserDep) -> ProjectOut:
    """Chi tiết 1 giáo án user được đọc (sở hữu / được chia sẻ / trong tổ)."""
    project, access = get_readable(db, project_id, user)
    owner_name = ""
    if access != "owner":
        owner = db.get(User, project.owner_id)
        owner_name = (owner.display_name or owner.email) if owner else ""
    return to_out(db, project, access=access, owner_name=owner_name)


@router.put("/{project_id}", response_model=ProjectOut)
async def update_project(project_id: int, payload: ProjectUpdate, db: DbDep, user: UserDep) -> ProjectOut:
    """Cập nhật metadata giáo án (chỉ chủ sở hữu)."""
    project = get_owned(db, project_id, user)
    data = payload.model_dump(exclude_unset=True)
    if "classroom_context" in data and data["classroom_context"] is not None:
        data["classroom_context"] = payload.classroom_context.model_dump()
    guardrails.enforce_project_text(data)  # chặn prompt-injection ở text giáo viên nhập
    repositories.update_project(db, project, data)
    return to_out(db, project)


@router.post("/{project_id}/duplicate", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
async def duplicate_project(project_id: int, db: DbDep, user: UserDep) -> ProjectOut:
    """Nhân bản giáo án thành bản CỦA MÌNH (title + " (Bản sao)", status=draft, stage giữ).

    Cho phép nhân bản cả bài NGƯỜI KHÁC nếu có quyền đọc (share 1-1 hoặc bài trong tổ) —
    đây là đường "muốn sửa bài trong tổ thì Nhân bản" (chia sẻ tổ là live-view chỉ đọc).
    Copy draft (nội dung/checklist/nguồn); KHÔNG copy documents (kho RAG là của owner cũ).
    """
    import copy

    source, _access = get_readable(db, project_id, user)
    data = {
        field: copy.deepcopy(getattr(source, field))
        for field in (
            "subject",
            "grade_level",
            "duration_minutes",
            "unit_topic",
            "textbook_series",
            "lesson_name",
            "num_periods",
            "template_id",
            "objectives",
            "key_concepts",
            "lesson_type",
            "student_level",
            "classroom_context",
            "available_materials",
            "safety_constraints",
            "output_options",
            "stage",
        )
    }
    data["title"] = f"{source.title} (Bản sao)"[:500]
    data["status"] = "draft"
    clone = repositories.create_project(db, user.id, data)
    src_draft = repositories.get_draft(db, project_id)
    if src_draft is not None:
        repositories.upsert_draft(
            db,
            clone.id,
            copy.deepcopy(src_draft.content_json or {}),
            copy.deepcopy(src_draft.checklist_json or []),
            copy.deepcopy(src_draft.source_chunks_json or []),
        )
    return to_out(db, clone)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(project_id: int, db: DbDep, user: UserDep) -> Response:
    """Xóa project (kèm draft + documents). Không thuộc quyền sở hữu -> 404."""
    project = get_owned(db, project_id, user)
    repositories.delete_shares_for_project(db, project_id)  # gỡ mọi chia sẻ liên quan
    repositories.delete_project(db, project)
    purge_project(project_id)  # dọn chunk khỏi vector store -> không để orphan
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --------------------------------------------------------------------------- #
# Chia sẻ giáo án (owner chia sẻ cho user khác xem)
# --------------------------------------------------------------------------- #


def _share_row(share: LessonShare, u: User | None) -> ShareRow:
    return ShareRow(
        id=share.id,
        user_id=share.shared_with_user_id,
        email=u.email if u else "",
        display_name=(u.display_name if u else ""),
        role=share.role,
        created_at=share.created_at,
    )


@router.get("/{project_id}/shares", response_model=list[ShareRow])
async def list_shares(project_id: int, db: DbDep, user: UserDep) -> list[ShareRow]:
    """Danh sách người đang được chia sẻ giáo án này (chỉ owner)."""
    get_owned(db, project_id, user)
    rows = repositories.list_shares_for_project(db, project_id)
    return [_share_row(s, db.get(User, s.shared_with_user_id)) for s in rows]


@router.post("/{project_id}/shares", response_model=ShareRow, status_code=status.HTTP_201_CREATED)
async def add_share(project_id: int, payload: ShareCreate, db: DbDep, user: UserDep) -> ShareRow:
    """Chia sẻ giáo án cho 1 email (chỉ owner)."""
    get_owned(db, project_id, user)
    email = payload.email.strip().lower()
    target = repositories.get_user_by_email(db, email)
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy người dùng với email này.",
        )
    if target.id == user.id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Không thể tự chia sẻ cho chính mình.",
        )
    share = repositories.create_share(
        db,
        project_id=project_id,
        owner_id=user.id,
        shared_with_user_id=target.id,
        role=payload.role,
    )
    return _share_row(share, target)


@router.delete("/{project_id}/shares/{share_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_share(project_id: int, share_id: int, db: DbDep, user: UserDep) -> Response:
    """Thu hồi 1 chia sẻ (chỉ owner)."""
    get_owned(db, project_id, user)
    share = repositories.get_share(db, share_id)
    if share is None or share.project_id != project_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy chia sẻ")
    repositories.delete_share(db, share)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
