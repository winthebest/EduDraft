"""Lesson routes (mục 9): projects CRUD, documents, generate, draft, checklist, export."""
from __future__ import annotations

import io
import logging
import time
import zipfile

from fastapi import APIRouter, HTTPException, Response, status
from fastapi.concurrency import run_in_threadpool

from src.agents.graph import run_generator
from src.api.deps import DbDep, QuotaUserDep, UserDep
from src.config import get_settings
from src.meminfo import peak_rss_mb
from src.models.db_models import LessonProject, User
from src.models.schemas import (
    STAGE_ORDER,
    ApproveMaterialRequest,
    DocumentCreate,
    DocumentOut,
    DraftOut,
    DraftUpdate,
    EvaluateResponse,
    GenerateMaterialsResponse,
    GeneratePhanCapResponse,
    GeneratePhieuRequest,
    GeneratePhieuResponse,
    GenerateResponse,
    IngestOut,
    MaterialResponse,
    PrecheckResponse,
    ProjectCreate,
    ProjectOut,
    ProjectUpdate,
    ProposeMaterialsResponse,
    RegenerateFieldRequest,
    RegenerateFieldResponse,
    SelectionsResponse,
    SelectionsUpdate,
    ShareCreate,
    ShareRow,
    SkeletonResponse,
    SyncResponse,
    UpdateMaterialRequest,
)
from src.services import evaluator, generator
from src.services.assemble import assemble_giaoan
from src.services.checklist import run_checklist
from src.services.export_docx import build_docx, build_student_docx, build_teacher_docx
from src.services.precheck import run_precheck
from src.services.retrieval import ingest_project, purge_project, retrieve_documents
from src.storage import repositories

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/projects", tags=["projects"])


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #


def _to_out(
    db, project: LessonProject, *, access: str = "owner", owner_name: str = ""
) -> ProjectOut:
    out = ProjectOut.model_validate(project)
    out.has_draft = repositories.get_draft(db, project.id) is not None
    out.access = access
    out.owner_name = owner_name
    return out


def _build_context(project: LessonProject) -> dict:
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


def _get_owned(db, project_id: int, user) -> LessonProject:
    project = repositories.get_project(db, project_id, user.id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy project")
    return project


def _get_readable(db, project_id: int, user) -> tuple[LessonProject, str]:
    """Project + quyền: 'owner' nếu sở hữu, hoặc role chia sẻ ('viewer'). Không có quyền -> 404.

    Dùng cho các endpoint CHỈ ĐỌC (xem/ tải) để người được chia sẻ cũng truy cập được.
    Các endpoint ghi vẫn dùng _get_owned -> người được chia sẻ không sửa được.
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


def _set_stage(db, project: LessonProject, target: str) -> None:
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


# --------------------------------------------------------------------------- #
# CRUD project
# --------------------------------------------------------------------------- #


@router.get("", response_model=list[ProjectOut])
async def list_projects(db: DbDep, user: UserDep) -> list[ProjectOut]:
    return [_to_out(db, p) for p in repositories.list_projects(db, user.id)]


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
async def create_project(payload: ProjectCreate, db: DbDep, user: UserDep) -> ProjectOut:
    data = payload.model_dump()
    data["classroom_context"] = payload.classroom_context.model_dump()
    project = repositories.create_project(db, user.id, data)
    return _to_out(db, project)


@router.get("/shared-with-me", response_model=list[ProjectOut])
async def shared_with_me(db: DbDep, user: UserDep) -> list[ProjectOut]:
    """Các giáo án người khác chia sẻ cho mình (chỉ xem)."""
    out: list[ProjectOut] = []
    for project, role in repositories.list_projects_shared_with(db, user.id):
        owner = db.get(User, project.owner_id)
        out.append(
            _to_out(
                db,
                project,
                access=role,
                owner_name=(owner.display_name or owner.email) if owner else "",
            )
        )
    return out


@router.get("/{project_id}", response_model=ProjectOut)
async def get_project(project_id: int, db: DbDep, user: UserDep) -> ProjectOut:
    project, access = _get_readable(db, project_id, user)
    owner_name = ""
    if access != "owner":
        owner = db.get(User, project.owner_id)
        owner_name = (owner.display_name or owner.email) if owner else ""
    return _to_out(db, project, access=access, owner_name=owner_name)


@router.put("/{project_id}", response_model=ProjectOut)
async def update_project(
    project_id: int, payload: ProjectUpdate, db: DbDep, user: UserDep
) -> ProjectOut:
    project = _get_owned(db, project_id, user)
    data = payload.model_dump(exclude_unset=True)
    if "classroom_context" in data and data["classroom_context"] is not None:
        data["classroom_context"] = payload.classroom_context.model_dump()
    repositories.update_project(db, project, data)
    return _to_out(db, project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(project_id: int, db: DbDep, user: UserDep) -> Response:
    """Xóa project (kèm draft + documents). Không thuộc quyền sở hữu -> 404."""
    project = _get_owned(db, project_id, user)
    repositories.delete_shares_for_project(db, project_id)  # gỡ mọi chia sẻ liên quan
    repositories.delete_project(db, project)
    purge_project(project_id)  # dọn chunk khỏi vector store -> không để orphan
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --------------------------------------------------------------------------- #
# Chia sẻ giáo án (owner chia sẻ cho user khác xem)
# --------------------------------------------------------------------------- #


def _share_row(share, u: User | None) -> ShareRow:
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
    _get_owned(db, project_id, user)
    rows = repositories.list_shares_for_project(db, project_id)
    return [_share_row(s, db.get(User, s.shared_with_user_id)) for s in rows]


@router.post("/{project_id}/shares", response_model=ShareRow, status_code=status.HTTP_201_CREATED)
async def add_share(
    project_id: int, payload: ShareCreate, db: DbDep, user: UserDep
) -> ShareRow:
    """Chia sẻ giáo án cho 1 email (chỉ owner)."""
    _get_owned(db, project_id, user)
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
async def remove_share(
    project_id: int, share_id: int, db: DbDep, user: UserDep
) -> Response:
    """Thu hồi 1 chia sẻ (chỉ owner)."""
    _get_owned(db, project_id, user)
    share = repositories.get_share(db, share_id)
    if share is None or share.project_id != project_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy chia sẻ"
        )
    repositories.delete_share(db, share)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --------------------------------------------------------------------------- #
# Documents (RAG source)
# --------------------------------------------------------------------------- #


@router.post(
    "/{project_id}/documents",
    response_model=DocumentOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_document(
    project_id: int, payload: DocumentCreate, db: DbDep, user: UserDep
) -> DocumentOut:
    _get_owned(db, project_id, user)
    doc = repositories.add_document(
        db, project_id, user.id, payload.filename, payload.content
    )
    return DocumentOut.model_validate(doc)


@router.post("/{project_id}/documents/ingest", response_model=IngestOut)
async def ingest_documents(project_id: int, db: DbDep, user: UserDep) -> IngestOut:
    """Nạp CHỦ ĐỘNG tài liệu nguồn của project vào kho RAG (tách khỏi /generate).

    Chunk + embed 1 lần, đánh dấu Document.status=embedded; gọi lại idempotent (không nhân
    đôi chunk). Embed nặng -> chạy threadpool để không chặn event loop. Lỗi -> status=failed.
    """
    _get_owned(db, project_id, user)
    docs = repositories.list_documents(db, project_id)
    if not docs:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Project chưa có tài liệu nguồn để nạp.",
        )
    documents = [
        {"id": d.id, "project_id": project_id, "filename": d.filename, "content": d.content}
        for d in docs
    ]
    try:
        summary = await run_in_threadpool(ingest_project, documents, project_id=project_id)
    except Exception as exc:  # noqa: BLE001 - đánh dấu failed + báo lỗi rõ cho người dùng
        repositories.set_documents_status(db, docs, "failed")
        logger.warning("ingest project=%d lỗi: %s", project_id, exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Nạp kho thất bại (vd thiếu VOYAGE_API_KEY / quota): {exc}",
        ) from exc

    repositories.set_documents_status(db, docs, "embedded", set_hash=True)
    logger.info(
        "ingest project=%d: %d tài liệu -> %d chunk (embedded)",
        project_id,
        len(docs),
        summary["chunk_count"],
    )
    return IngestOut(
        project_id=project_id,
        document_count=len(docs),
        chunk_count=summary["chunk_count"],
        status="embedded",
    )


@router.get("/{project_id}/documents", response_model=list[DocumentOut])
async def list_project_documents(
    project_id: int, db: DbDep, user: UserDep
) -> list[DocumentOut]:
    """Liệt kê tài liệu nguồn của project kèm status nạp kho (uploaded/embedded/failed)."""
    _get_readable(db, project_id, user)
    return [DocumentOut.model_validate(d) for d in repositories.list_documents(db, project_id)]


# --------------------------------------------------------------------------- #
# Generate / Draft / Checklist
# --------------------------------------------------------------------------- #


@router.post("/{project_id}/generate-skeleton", response_model=SkeletonResponse)
async def generate_skeleton(project_id: int, db: DbDep, user: QuotaUserDep) -> SkeletonResponse:
    """Bước 2 (flow) — sinh CHỈ khung giáo án (mục tiêu + thiết bị dự kiến + tiến trình).

    Lưu khung vào draft (merge, giữ các phần cũ nếu có) và chuyển stage -> skeleton. Học
    liệu/quiz để các bước sau. retrieve + LLM blocking -> đẩy threadpool (không chặn event loop).
    """
    project = _get_owned(db, project_id, user)
    documents = [
        {"id": d.id, "project_id": project_id, "filename": d.filename, "content": d.content}
        for d in repositories.list_documents(db, project_id)
    ]
    context = _build_context(project)

    def _run() -> tuple[list, dict, bool]:
        srcs = retrieve_documents(documents, context, top_k=get_settings().rag_top_k)
        skel, mock = generator.generate_skeleton(context, srcs)
        return srcs, skel, mock

    started = time.perf_counter()
    sources, skeleton, used_mock = await run_in_threadpool(_run)
    elapsed = round(time.perf_counter() - started, 2)
    logger.info(
        "generate-skeleton: project=%d trong %.2fs (used_mock=%s, %d nguồn)",
        project_id,
        elapsed,
        used_mock,
        len(documents),
    )

    # Merge khung vào draft hiện có (nếu GV chạy lại): ghi đè các khóa khung, giữ phần khác.
    existing = repositories.get_draft(db, project_id)
    content = dict(existing.content_json or {}) if existing else {}
    content.update(skeleton)
    repositories.upsert_draft(
        db,
        project_id,
        content_json=content,
        checklist_json=(existing.checklist_json if existing else []),
        source_chunks_json=sources,
    )
    _set_stage(db, project, "skeleton")

    return SkeletonResponse(
        project_id=project_id,
        draft=content,
        stage=project.stage,
        used_mock=used_mock,
        elapsed_seconds=elapsed,
    )


@router.post("/{project_id}/propose-materials", response_model=ProposeMaterialsResponse)
async def propose_materials(
    project_id: int, db: DbDep, user: QuotaUserDep
) -> ProposeMaterialsResponse:
    """Bước 3 (flow) — AI đề xuất loại học liệu cho từng hoạt động (chưa sinh nội dung).

    Cần đã có khung (draft.procedure). Lưu vào draft.content_json['material_proposals'] và
    chuyển stage -> proposed. GV chọn ở Bước 4 (PUT /selections).
    """
    project = _get_owned(db, project_id, user)
    draft = repositories.get_draft(db, project_id)
    skeleton = dict(draft.content_json or {}) if draft else {}
    if not skeleton.get("procedure"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Chưa có khung giáo án. Hãy tạo khung (generate-skeleton) trước.",
        )

    documents = [
        {"id": d.id, "project_id": project_id, "filename": d.filename, "content": d.content}
        for d in repositories.list_documents(db, project_id)
    ]
    context = _build_context(project)

    def _run() -> tuple[dict, bool]:
        srcs = retrieve_documents(documents, context, top_k=get_settings().rag_top_k)
        return generator.propose_materials(context, skeleton, srcs)

    proposals, used_mock = await run_in_threadpool(_run)

    skeleton["material_proposals"] = proposals
    repositories.upsert_draft(
        db,
        project_id,
        content_json=skeleton,
        checklist_json=(draft.checklist_json if draft else []),
        source_chunks_json=(draft.source_chunks_json if draft else []),
    )
    _set_stage(db, project, "proposed")
    logger.info(
        "propose-materials: project=%d (used_mock=%s, %d hoạt động có đề xuất)",
        project_id,
        used_mock,
        len(proposals),
    )
    return ProposeMaterialsResponse(
        project_id=project_id, proposals=proposals, stage=project.stage, used_mock=used_mock
    )


@router.put("/{project_id}/selections", response_model=SelectionsResponse)
async def update_selections(
    project_id: int, payload: SelectionsUpdate, db: DbDep, user: UserDep
) -> SelectionsResponse:
    """Bước 4 (flow) — lưu lựa chọn học liệu của GV (không gọi LLM).

    ``selections`` thay thế toàn bộ map cũ (FE gửi đầy đủ). ``stage`` (tùy chọn) cho phép
    tiến sang configured khi GV bấm 'Tiếp tục'.
    """
    project = _get_owned(db, project_id, user)
    draft = repositories.get_draft(db, project_id)
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chưa có draft")

    content = dict(draft.content_json or {})
    content["selections"] = payload.selections
    repositories.upsert_draft(
        db,
        project_id,
        content_json=content,
        checklist_json=draft.checklist_json,
        source_chunks_json=draft.source_chunks_json,
    )
    if payload.stage is not None:
        _set_stage(db, project, payload.stage)
    return SelectionsResponse(
        project_id=project_id, selections=payload.selections, stage=project.stage
    )


@router.post("/{project_id}/generate-materials", response_model=GenerateMaterialsResponse)
async def generate_materials(
    project_id: int, db: DbDep, user: QuotaUserDep
) -> GenerateMaterialsResponse:
    """Bước 6 (flow) — sinh nội dung CHỈ các học liệu GV đã chọn (theo type + config).

    Đọc material_proposals + selections trong draft. Mỗi học liệu đã chọn -> 1 call sinh
    (bản HS + bản GV). Lưu vào draft['generated_materials'], chuyển stage -> generated.
    """
    project = _get_owned(db, project_id, user)
    draft = repositories.get_draft(db, project_id)
    content = dict(draft.content_json or {}) if draft else {}
    proposals = content.get("material_proposals") or {}
    selections = content.get("selections") or {}
    procedure = content.get("procedure") or []

    # Gom các đề xuất đã chọn theo đúng thứ tự hoạt động -> (hoạt động, đề xuất, config).
    chosen: list[tuple[dict, dict, dict]] = []
    for step in procedure:
        pid = step.get("phase_id")
        sel = selections.get(pid) or {}
        for prop in proposals.get(pid, []):
            entry = sel.get(prop["id"]) or {}
            if entry.get("selected"):
                chosen.append((step, prop, entry.get("config") or {}))
    if not chosen:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Chưa chọn học liệu nào để sinh. Hãy chọn ở bước đề xuất.",
        )

    documents = [
        {"id": d.id, "project_id": project_id, "filename": d.filename, "content": d.content}
        for d in repositories.list_documents(db, project_id)
    ]
    context = _build_context(project)

    def _run() -> tuple[list[dict], bool]:
        srcs = retrieve_documents(documents, context, top_k=get_settings().rag_top_k)
        out: list[dict] = []
        any_mock = False
        for step, prop, config in chosen:
            data, mock = generator.generate_material(prop["type"], context, step, config, srcs)
            any_mock = any_mock or mock
            out.append(
                {
                    "id": prop["id"],
                    "phase_id": step.get("phase_id", ""),
                    "type": prop["type"],
                    "title": prop.get("label", ""),
                    "student_view": data["student_view"],
                    "teacher_view": data["teacher_view"],
                    "approved": False,
                }
            )
        return out, any_mock

    started = time.perf_counter()
    materials, used_mock = await run_in_threadpool(_run)
    elapsed = round(time.perf_counter() - started, 2)

    content["generated_materials"] = materials
    repositories.upsert_draft(
        db,
        project_id,
        content_json=content,
        checklist_json=(draft.checklist_json if draft else []),
        source_chunks_json=(draft.source_chunks_json if draft else []),
    )
    _set_stage(db, project, "generated")
    logger.info(
        "generate-materials: project=%d sinh %d học liệu trong %.2fs (used_mock=%s)",
        project_id,
        len(materials),
        elapsed,
        used_mock,
    )
    return GenerateMaterialsResponse(
        project_id=project_id, materials=materials, stage=project.stage, used_mock=used_mock
    )


def _draft_content_or_404(db, project_id: int) -> tuple:
    """Trả (draft, content dict) hoặc 404 nếu chưa có draft."""
    draft = repositories.get_draft(db, project_id)
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chưa có draft")
    return draft, dict(draft.content_json or {})


def _find_material(content: dict, material_id: str) -> tuple[list, int]:
    """Tìm chỉ số học liệu trong generated_materials theo id; không có -> 404."""
    materials = list(content.get("generated_materials") or [])
    idx = next((i for i, m in enumerate(materials) if m.get("id") == material_id), -1)
    if idx < 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy học liệu."
        )
    return materials, idx


def _save_materials(db, project_id: int, draft, content: dict, materials: list) -> None:
    content["generated_materials"] = materials
    repositories.upsert_draft(
        db,
        project_id,
        content_json=content,
        checklist_json=draft.checklist_json,
        source_chunks_json=draft.source_chunks_json,
    )


@router.put("/{project_id}/materials/{material_id}/approve", response_model=MaterialResponse)
async def approve_material(
    project_id: int,
    material_id: str,
    payload: ApproveMaterialRequest,
    db: DbDep,
    user: UserDep,
) -> MaterialResponse:
    """Bước 7 (flow) — GV duyệt / bỏ duyệt 1 học liệu (không gọi LLM)."""
    _get_owned(db, project_id, user)
    draft, content = _draft_content_or_404(db, project_id)
    materials, idx = _find_material(content, material_id)
    materials[idx] = {**materials[idx], "approved": payload.approved}
    _save_materials(db, project_id, draft, content, materials)
    return MaterialResponse(material=materials[idx])


@router.put("/{project_id}/materials/{material_id}", response_model=MaterialResponse)
async def update_material(
    project_id: int,
    material_id: str,
    payload: UpdateMaterialRequest,
    db: DbDep,
    user: UserDep,
) -> MaterialResponse:
    """Bước 7 (flow) — GV sửa TAY nội dung 1 học liệu (bản HS + bản GV). Không gọi LLM.

    Reset approved=False vì nội dung đã đổi -> GV rà & duyệt lại cho chắc.
    """
    _get_owned(db, project_id, user)
    draft, content = _draft_content_or_404(db, project_id)
    materials, idx = _find_material(content, material_id)
    materials[idx] = {
        **materials[idx],
        "student_view": payload.student_view,
        "teacher_view": payload.teacher_view,
        "approved": False,
    }
    _save_materials(db, project_id, draft, content, materials)
    return MaterialResponse(material=materials[idx])


@router.post("/{project_id}/sync", response_model=SyncResponse)
async def sync_giaoan(project_id: int, db: DbDep, user: QuotaUserDep) -> SyncResponse:
    """Bước 8 (flow) — đồng bộ học liệu ĐÃ DUYỆT vào giáo án (mục II + III + phụ lục).

    Cần ít nhất 1 học liệu approved. Đánh số phụ lục + dẫn chiếu (rule-based), rồi AI viết
    d) Tổ chức thực hiện bám a/b/c + học liệu (1 call, lỗi/không key -> giữ văn bản mẫu).
    LLM blocking -> threadpool. Chuyển stage -> synced.
    """
    project = _get_owned(db, project_id, user)
    draft, content = _draft_content_or_404(db, project_id)
    approved = [m for m in (content.get("generated_materials") or []) if m.get("approved")]
    if not approved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Chưa duyệt học liệu nào. Hãy duyệt ít nhất một học liệu trước khi đồng bộ.",
        )

    documents = [
        {"id": d.id, "project_id": project_id, "filename": d.filename, "content": d.content}
        for d in repositories.list_documents(db, project_id)
    ]
    context = _build_context(project)

    def _run() -> tuple[dict, bool]:
        srcs = retrieve_documents(documents, context, top_k=get_settings().rag_top_k)
        assembled = assemble_giaoan(content)
        return generator.enrich_to_chuc(context, assembled, srcs)

    synced, used_fallback = await run_in_threadpool(_run)
    repositories.upsert_draft(
        db,
        project_id,
        content_json=synced,
        checklist_json=draft.checklist_json,
        source_chunks_json=draft.source_chunks_json,
    )
    _set_stage(db, project, "synced")
    logger.info(
        "sync: project=%d ghép %d học liệu (to_chuc AI=%s)",
        project_id,
        len(approved),
        not used_fallback,
    )
    return SyncResponse(
        project_id=project_id,
        draft=synced,
        stage=project.stage,
        appendix=synced.get("appendix", []),
    )


@router.post("/{project_id}/precheck", response_model=PrecheckResponse)
async def precheck(project_id: int, db: DbDep, user: UserDep) -> PrecheckResponse:
    """Bước 9 (flow) — kiểm tra giáo án trước khi xuất (thời lượng + cảnh báo mạng).

    Rule-based (không LLM). Lưu kết quả vào draft['precheck'] và chuyển stage -> checked.
    """
    project = _get_owned(db, project_id, user)
    draft, content = _draft_content_or_404(db, project_id)
    result = run_precheck(content, _build_context(project))

    content["precheck"] = result
    repositories.upsert_draft(
        db,
        project_id,
        content_json=content,
        checklist_json=draft.checklist_json,
        source_chunks_json=draft.source_chunks_json,
    )
    _set_stage(db, project, "checked")
    return PrecheckResponse(project_id=project_id, stage=project.stage, **result)


@router.post("/{project_id}/evaluate", response_model=EvaluateResponse)
async def evaluate_lesson(project_id: int, db: DbDep, user: QuotaUserDep) -> EvaluateResponse:
    """Bước Kiểm tra — chấm chất lượng giáo án sau khi sinh.

    Gồm rule checks tất định (fail = chặn Hoàn tất) + LLM judge 3 trục mềm (tư vấn).
    Lưu kết quả vào draft['evaluation'] để hiển thị lại khi tải trang.
    """
    project = _get_owned(db, project_id, user)
    draft, content = _draft_content_or_404(db, project_id)
    sources = draft.source_chunks_json or []
    # judge gọi LLM (blocking) -> đẩy threadpool để không chặn event loop (như /generate).
    result = await run_in_threadpool(
        evaluator.evaluate, content, _build_context(project), sources
    )

    content["evaluation"] = result
    repositories.upsert_draft(
        db,
        project_id,
        content_json=content,
        checklist_json=draft.checklist_json,
        source_chunks_json=draft.source_chunks_json,
    )
    return EvaluateResponse(project_id=project_id, **result)


@router.post("/{project_id}/generate", response_model=GenerateResponse)
async def generate(project_id: int, db: DbDep, user: QuotaUserDep) -> GenerateResponse:
    """Chạy LangGraph generator (blocking) -> lưu draft + checklist."""
    project = _get_owned(db, project_id, user)
    documents = [
        {"id": d.id, "project_id": project_id, "filename": d.filename, "content": d.content}
        for d in repositories.list_documents(db, project_id)
    ]

    started = time.perf_counter()
    logger.info("generate: project=%d BẮT ĐẦU, peak RSS = %.1f MB", project_id, peak_rss_mb())
    # run_generator là blocking (OCR/embed/LLM). Đẩy ra threadpool để KHÔNG chặn
    # event loop -> /health vẫn trả lời -> Render không tưởng nhầm app chết rồi kill (502).
    result = await run_in_threadpool(run_generator, _build_context(project), documents)
    elapsed = round(time.perf_counter() - started, 2)
    logger.info(
        "generate: project=%d trong %.2fs (used_mock=%s, %d nguồn), peak RSS = %.1f MB",
        project_id,
        elapsed,
        result["used_mock"],
        len(documents),
        peak_rss_mb(),
    )

    repositories.upsert_draft(
        db,
        project_id,
        content_json=result["draft"],
        checklist_json=result["checklist"],
        source_chunks_json=result["source_chunks"],
    )
    updates: dict = {}
    if project.status == "exported":
        updates["status"] = "draft"
    # Đường tắt sinh đủ (one-shot): đặt thẳng stage='synced' (mục II/III đã đầy) — bỏ qua
    # ràng buộc tiến-1-bước vì đây là lối tắt ngoài flow giai đoạn.
    if project.stage not in ("synced", "checked", "exported"):
        updates["stage"] = "synced"
    if updates:
        repositories.update_project(db, project, updates)

    return GenerateResponse(
        project_id=project_id,
        draft=result["draft"],
        checklist=result["checklist"],
        source_chunks=result["source_chunks"],
        warnings=result["warnings"],
        used_mock=result["used_mock"],
        elapsed_seconds=elapsed,
    )


@router.post("/{project_id}/regenerate-field", response_model=RegenerateFieldResponse)
async def regenerate_field(
    project_id: int, payload: RegenerateFieldRequest, db: DbDep, user: QuotaUserDep
) -> RegenerateFieldResponse:
    """Sinh lại đúng một cột của draft, giữ nguyên các cột còn lại (FR-10).

    Không lưu DB — trả value + citation về để frontend ghép vào draft đang sửa, giáo
    viên rà rồi tự lưu như thường.
    """
    project = _get_owned(db, project_id, user)
    if payload.field not in generator.SUPPORTED_FIELDS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Không hỗ trợ sinh lại cột '{payload.field}'.",
        )

    documents = [
        {"id": d.id, "project_id": project_id, "filename": d.filename, "content": d.content}
        for d in repositories.list_documents(db, project_id)
    ]
    context = _build_context(project)
    sources = retrieve_documents(documents, context, top_k=get_settings().rag_top_k)
    value, citation, used_mock = generator.generate_field(
        payload.field, context, payload.draft, sources
    )
    logger.info(
        "regenerate-field: project=%d field=%s (used_mock=%s)",
        project_id,
        payload.field,
        used_mock,
    )
    return RegenerateFieldResponse(
        field=payload.field, value=value, citation=citation, used_mock=used_mock
    )


@router.post("/{project_id}/generate-phieu", response_model=GeneratePhieuResponse)
async def generate_phieu(
    project_id: int, payload: GeneratePhieuRequest, db: DbDep, user: QuotaUserDep
) -> GeneratePhieuResponse:
    """Sinh phiếu học tập cho 1 hoạt động (từ editor) — không lưu, trả về để FE ghép."""
    project = _get_owned(db, project_id, user)
    documents = [
        {"id": d.id, "project_id": project_id, "filename": d.filename, "content": d.content}
        for d in repositories.list_documents(db, project_id)
    ]
    context = _build_context(project)
    sources = retrieve_documents(documents, context, top_k=get_settings().rag_top_k)
    items, used_mock = generator.generate_phieu(context, payload.model_dump(), sources)
    return GeneratePhieuResponse(items=items, used_mock=used_mock)


@router.post("/{project_id}/generate-phan-cap", response_model=GeneratePhanCapResponse)
async def generate_phan_cap(
    project_id: int, payload: GeneratePhieuRequest, db: DbDep, user: QuotaUserDep
) -> GeneratePhanCapResponse:
    """Sinh phân cấp 3 mức cho hoạt động Luyện tập (từ editor) — không lưu, trả FE ghép."""
    project = _get_owned(db, project_id, user)
    documents = [
        {"id": d.id, "project_id": project_id, "filename": d.filename, "content": d.content}
        for d in repositories.list_documents(db, project_id)
    ]
    context = _build_context(project)
    sources = retrieve_documents(documents, context, top_k=get_settings().rag_top_k)
    phan_cap, used_mock = generator.generate_phan_cap(context, payload.model_dump(), sources)
    return GeneratePhanCapResponse(phan_cap=phan_cap, used_mock=used_mock)


@router.get("/{project_id}/draft", response_model=DraftOut)
async def get_draft(project_id: int, db: DbDep, user: UserDep) -> DraftOut:
    project, _ = _get_readable(db, project_id, user)
    draft = repositories.get_draft(db, project_id)
    if draft is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chưa có draft. Hãy generate trước.",
        )
    return DraftOut(
        project_id=project_id,
        draft=draft.content_json,
        checklist=draft.checklist_json,
        source_chunks=draft.source_chunks_json,
        status=draft.status,
        stage=project.stage,
    )


@router.put("/{project_id}/draft", response_model=DraftOut)
async def update_draft(
    project_id: int, payload: DraftUpdate, db: DbDep, user: UserDep
) -> DraftOut:
    """Lưu chỉnh sửa từ editor: merge module được gửi vào draft hiện tại."""
    project = _get_owned(db, project_id, user)
    draft = repositories.get_draft(db, project_id)
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chưa có draft")

    content = dict(draft.content_json or {})
    content.update(payload.draft or {})

    checklist = draft.checklist_json
    if payload.recompute_checklist:
        checklist = run_checklist(content, _build_context(project))

    repositories.upsert_draft(
        db,
        project_id,
        content_json=content,
        checklist_json=checklist,
        source_chunks_json=draft.source_chunks_json,
    )
    if payload.status is not None:
        repositories.update_project(db, project, {"status": payload.status})
    # "Duyệt khung" và các chuyển stage khác từ editor: lưu chỉnh sửa + tiến stage 1 bước.
    if payload.stage is not None:
        _set_stage(db, project, payload.stage)

    return DraftOut(
        project_id=project_id,
        draft=content,
        checklist=checklist,
        source_chunks=draft.source_chunks_json,
        status=payload.status or draft.status,
        stage=project.stage,
    )


@router.post("/{project_id}/checklist", response_model=list)
async def recompute_checklist(project_id: int, db: DbDep, user: UserDep) -> list:
    """Chạy lại checklist rule-based trên draft hiện tại."""
    project = _get_owned(db, project_id, user)
    draft = repositories.get_draft(db, project_id)
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chưa có draft")
    checklist = run_checklist(draft.content_json, _build_context(project))
    repositories.upsert_draft(
        db,
        project_id,
        content_json=draft.content_json,
        checklist_json=checklist,
        source_chunks_json=draft.source_chunks_json,
    )
    return checklist


@router.get("/{project_id}/export.docx")
async def export_docx(project_id: int, db: DbDep, user: UserDep) -> Response:
    project, access = _get_readable(db, project_id, user)
    draft = repositories.get_draft(db, project_id)
    if draft is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chưa có draft để export.",
        )
    data = build_docx(_build_context(project), draft.content_json, draft.checklist_json)
    if access == "owner":
        repositories.update_project(db, project, {"status": "exported"})

    filename = f"giao_an_{project_id}.docx"
    return Response(
        content=data,
        media_type=(
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        ),
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{project_id}/export-bundle.zip")
async def export_bundle(project_id: int, db: DbDep, user: UserDep) -> Response:
    """Bước 10 (flow) — xuất TRỌN BỘ dạng ZIP: giáo án + phiếu bản HS + đáp án bản GV.

    Đóng gói nhiều artifact để GV tải 1 lần. Chuyển stage -> exported.
    """
    project, access = _get_readable(db, project_id, user)
    draft = repositories.get_draft(db, project_id)
    if draft is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Chưa có draft để export."
        )
    context = _build_context(project)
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
