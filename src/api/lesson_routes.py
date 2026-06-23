"""Lesson routes (mục 9): projects CRUD, documents, generate, draft, checklist, export."""
from __future__ import annotations

import logging
import time

from fastapi import APIRouter, HTTPException, Response, status
from fastapi.concurrency import run_in_threadpool

from src.agents.graph import run_generator
from src.api.deps import DbDep, UserDep
from src.config import get_settings
from src.meminfo import peak_rss_mb
from src.models.db_models import LessonProject
from src.models.schemas import (
    ClassifyOut,
    DocumentCreate,
    DocumentOut,
    DraftOut,
    DraftUpdate,
    GeneratePhieuRequest,
    GeneratePhieuResponse,
    GenerateResponse,
    IngestOut,
    ProjectCreate,
    ProjectOut,
    ProjectUpdate,
    RegenerateFieldRequest,
    RegenerateFieldResponse,
)
from src.services import generator
from src.services.checklist import run_checklist
from src.services.classify import classify_lesson_type
from src.services.export_docx import build_docx
from src.services.retrieval import ingest_project, purge_project, retrieve_documents
from src.storage import repositories

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/projects", tags=["projects"])


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #


def _to_out(db, project: LessonProject) -> ProjectOut:
    out = ProjectOut.model_validate(project)
    out.has_draft = repositories.get_draft(db, project.id) is not None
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


@router.get("/{project_id}", response_model=ProjectOut)
async def get_project(project_id: int, db: DbDep, user: UserDep) -> ProjectOut:
    return _to_out(db, _get_owned(db, project_id, user))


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
    repositories.delete_project(db, project)
    purge_project(project_id)  # dọn chunk khỏi vector store -> không để orphan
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
    _get_owned(db, project_id, user)
    return [DocumentOut.model_validate(d) for d in repositories.list_documents(db, project_id)]


# --------------------------------------------------------------------------- #
# Generate / Draft / Checklist
# --------------------------------------------------------------------------- #


@router.post("/{project_id}/classify", response_model=ClassifyOut)
async def classify(project_id: int, db: DbDep, user: UserDep) -> ClassifyOut:
    """FR-18 — đề xuất loại bài từ thông tin bài + tài liệu nguồn (không tự lưu).

    Giáo viên xác nhận rồi lưu qua PUT /projects/{id} (field lesson_type).
    """
    project = _get_owned(db, project_id, user)
    sources = [
        {"filename": d.filename, "content": d.content}
        for d in repositories.list_documents(db, project_id)
    ]
    result, used_mock = classify_lesson_type(_build_context(project), sources)
    return ClassifyOut(used_mock=used_mock, **result)


@router.post("/{project_id}/generate", response_model=GenerateResponse)
async def generate(project_id: int, db: DbDep, user: UserDep) -> GenerateResponse:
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
    if project.status == "exported":
        repositories.update_project(db, project, {"status": "draft"})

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
    project_id: int, payload: RegenerateFieldRequest, db: DbDep, user: UserDep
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
    project_id: int, payload: GeneratePhieuRequest, db: DbDep, user: UserDep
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


@router.get("/{project_id}/draft", response_model=DraftOut)
async def get_draft(project_id: int, db: DbDep, user: UserDep) -> DraftOut:
    _get_owned(db, project_id, user)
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

    return DraftOut(
        project_id=project_id,
        draft=content,
        checklist=checklist,
        source_chunks=draft.source_chunks_json,
        status=payload.status or draft.status,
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
    project = _get_owned(db, project_id, user)
    draft = repositories.get_draft(db, project_id)
    if draft is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chưa có draft để export.",
        )
    data = build_docx(_build_context(project), draft.content_json, draft.checklist_json)
    repositories.update_project(db, project, {"status": "exported"})

    filename = f"giao_an_{project_id}.docx"
    return Response(
        content=data,
        media_type=(
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        ),
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
