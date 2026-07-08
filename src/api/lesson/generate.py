"""Sinh giáo án (LangGraph), đánh giá, precheck, sinh lại field/phiếu, draft + checklist."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from src.api.deps import DbDep, QuotaUserDep, UserDep
from src.api.lesson.common import (
    build_context,
    get_owned,
    get_readable,
    logger,
    mark_draft_dirty,
    retrieve_or_degrade,
    set_stage,
)
from src.models.schemas import (
    DraftOut,
    DraftUpdate,
    EvaluateResponse,
    FlagFeedbackRequest,
    FlagFeedbackResponse,
    GeneratePhanCapResponse,
    GeneratePhieuRequest,
    GeneratePhieuResponse,
    PrecheckResponse,
    RegenerateFieldRequest,
    RegenerateFieldResponse,
)
from src.services import evaluator, generator
from src.services.checklist import run_checklist
from src.services.precheck import run_precheck
from src.services.rich_text import sanitize_rich_leaves
from src.storage import repositories

router = APIRouter(prefix="/projects", tags=["projects"])


def _project_documents(db: Session, project_id: int) -> list[dict]:
    return [
        {"id": d.id, "project_id": project_id, "filename": d.filename, "content": d.content}
        for d in repositories.list_documents(db, project_id)
    ]


def _draft_content_or_404(db: Session, project_id: int) -> tuple:
    draft = repositories.get_draft(db, project_id)
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chưa có draft")
    return draft, dict(draft.content_json or {})


@router.post("/{project_id}/precheck", response_model=PrecheckResponse)
async def precheck(project_id: int, db: DbDep, user: UserDep) -> PrecheckResponse:
    """Bước 9 (flow) — kiểm tra giáo án trước khi xuất (thời lượng + cảnh báo mạng).

    Rule-based (không LLM). Lưu kết quả vào draft['precheck'] và chuyển stage -> checked.
    """
    project = get_owned(db, project_id, user)
    draft, content = _draft_content_or_404(db, project_id)
    result = run_precheck(content, build_context(project))

    content["precheck"] = result
    repositories.upsert_draft(
        db,
        project_id,
        content_json=content,
        checklist_json=draft.checklist_json,
        source_chunks_json=draft.source_chunks_json,
    )
    set_stage(db, project, "checked")
    return PrecheckResponse(project_id=project_id, stage=project.stage, **result)


@router.post("/{project_id}/evaluate", response_model=EvaluateResponse)
async def evaluate_lesson(project_id: int, db: DbDep, user: UserDep) -> EvaluateResponse:
    """Bước Kiểm tra — rà chất lượng giáo án sau khi sinh (THUẦN TẤT ĐỊNH, không LLM).

    Gồm rule checks (fail = chặn Hoàn tất) + review_flags "rọi" chỗ cần rà (đều tất định).
    KHÔNG gọi LLM judge -> chạy tức thì, không tốn quota (nên dùng UserDep thay QuotaUserDep).
    Lưu kết quả vào draft['evaluation'] để hiển thị lại khi tải trang.
    """
    project = get_owned(db, project_id, user)
    draft, content = _draft_content_or_404(db, project_id)
    sources = draft.source_chunks_json or []
    context = build_context(project)
    # Thuần rule-based (không LLM) nhưng vẫn đẩy threadpool cho nhẹ event loop.
    result = await run_in_threadpool(lambda: evaluator.evaluate(content, context, sources, run_judge=False))

    # Giữ feedback "đã kiểm/bỏ qua" của GV cho các flag CÒN tồn tại sau khi chấm lại.
    old_fb = (content.get("evaluation") or {}).get("feedback") or {}
    flag_ids = {f["id"] for f in result["flags"]}
    result["feedback"] = {k: v for k, v in old_fb.items() if k in flag_ids}

    content["evaluation"] = result
    repositories.upsert_draft(
        db,
        project_id,
        content_json=content,
        checklist_json=draft.checklist_json,
        source_chunks_json=draft.source_chunks_json,
    )
    return EvaluateResponse(project_id=project_id, **result)


@router.post("/{project_id}/flag-feedback", response_model=FlagFeedbackResponse)
async def flag_feedback(
    project_id: int, payload: FlagFeedbackRequest, db: DbDep, user: QuotaUserDep
) -> FlagFeedbackResponse:
    """GV đánh dấu 1 flag 'Cần rà soát' = đã kiểm / bỏ qua (flag thừa) / hoàn tác.

    Lưu vào draft['evaluation']['feedback'] -> vừa giữ trạng thái khi tải lại, vừa GOM
    nhãn precision dần (checked = đáng rà, dismissed = flag thừa) cho flywheel sau này.
    """
    get_owned(db, project_id, user)
    draft, content = _draft_content_or_404(db, project_id)
    evaluation = content.get("evaluation")
    if not evaluation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chưa kiểm tra chất lượng.")
    flag_ids = {f["id"] for f in evaluation.get("flags") or []}
    if payload.flag_id not in flag_ids:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Flag không tồn tại.")

    fb = dict(evaluation.get("feedback") or {})
    if payload.status == "reset":
        fb.pop(payload.flag_id, None)
    else:
        fb[payload.flag_id] = payload.status
    evaluation["feedback"] = fb
    content["evaluation"] = evaluation
    repositories.upsert_draft(
        db,
        project_id,
        content_json=content,
        checklist_json=draft.checklist_json,
        source_chunks_json=draft.source_chunks_json,
    )
    return FlagFeedbackResponse(project_id=project_id, flag_id=payload.flag_id, status=payload.status, feedback=fb)


@router.post("/{project_id}/regenerate-field", response_model=RegenerateFieldResponse)
async def regenerate_field(
    project_id: int, payload: RegenerateFieldRequest, db: DbDep, user: QuotaUserDep
) -> RegenerateFieldResponse:
    """Sinh lại đúng một cột của draft, giữ nguyên các cột còn lại (FR-10).

    Không lưu DB — trả value + citation về để frontend ghép vào draft đang sửa, giáo
    viên rà rồi tự lưu như thường.
    """
    project = get_owned(db, project_id, user)
    if payload.field not in generator.SUPPORTED_FIELDS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Không hỗ trợ sinh lại cột '{payload.field}'.",
        )

    documents = _project_documents(db, project_id)
    context = build_context(project)

    def _run() -> tuple[str, dict | None, bool]:
        # retrieve + LLM đều blocking -> đẩy threadpool để không chặn event loop.
        sources = retrieve_or_degrade(documents, context)
        return generator.generate_field(payload.field, context, payload.draft, sources)

    value, citation, used_mock = await run_in_threadpool(_run)
    logger.info(
        "regenerate-field: project=%d field=%s (used_mock=%s)",
        project_id,
        payload.field,
        used_mock,
    )
    return RegenerateFieldResponse(field=payload.field, value=value, citation=citation, used_mock=used_mock)


@router.post("/{project_id}/generate-phieu", response_model=GeneratePhieuResponse)
async def generate_phieu(
    project_id: int, payload: GeneratePhieuRequest, db: DbDep, user: QuotaUserDep
) -> GeneratePhieuResponse:
    """Sinh phiếu học tập cho 1 hoạt động (từ editor) — không lưu, trả về để FE ghép."""
    project = get_owned(db, project_id, user)
    documents = _project_documents(db, project_id)
    context = build_context(project)

    def _run() -> tuple[list, bool]:
        # retrieve + LLM đều blocking -> đẩy threadpool để không chặn event loop.
        sources = retrieve_or_degrade(documents, context)
        return generator.generate_phieu(context, payload.model_dump(), sources)

    items, used_mock = await run_in_threadpool(_run)
    return GeneratePhieuResponse(items=items, used_mock=used_mock)


@router.post("/{project_id}/generate-phan-cap", response_model=GeneratePhanCapResponse)
async def generate_phan_cap(
    project_id: int, payload: GeneratePhieuRequest, db: DbDep, user: QuotaUserDep
) -> GeneratePhanCapResponse:
    """Sinh phân cấp 3 mức cho hoạt động Luyện tập (từ editor) — không lưu, trả FE ghép."""
    project = get_owned(db, project_id, user)
    documents = _project_documents(db, project_id)
    context = build_context(project)

    def _run() -> tuple[list, bool]:
        # retrieve + LLM đều blocking -> đẩy threadpool để không chặn event loop.
        sources = retrieve_or_degrade(documents, context)
        return generator.generate_phan_cap(context, payload.model_dump(), sources)

    phan_cap, used_mock = await run_in_threadpool(_run)
    return GeneratePhanCapResponse(phan_cap=phan_cap, used_mock=used_mock)


@router.get("/{project_id}/draft", response_model=DraftOut)
async def get_draft(project_id: int, db: DbDep, user: UserDep) -> DraftOut:
    """Bản nháp + checklist + nguồn trích của giáo án user được đọc; chưa sinh -> 404."""
    project, _ = get_readable(db, project_id, user)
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
        status=project.status,
        stage=project.stage,
    )


@router.put("/{project_id}/draft", response_model=DraftOut)
async def update_draft(project_id: int, payload: DraftUpdate, db: DbDep, user: UserDep) -> DraftOut:
    """Lưu chỉnh sửa từ editor: merge module được gửi vào draft hiện tại."""
    project = get_owned(db, project_id, user)
    draft = repositories.get_draft(db, project_id)
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chưa có draft")

    # GV có thể gửi rich text (HTML subset RTE) trong các ô sửa -> sanitize whitelist
    # trước khi lưu, chống XSS/tag lạ; text thường đi qua nguyên vẹn.
    content = dict(draft.content_json or {})
    content.update(sanitize_rich_leaves(payload.draft or {}))

    checklist = draft.checklist_json
    if payload.recompute_checklist:
        checklist = run_checklist(content, build_context(project))

    repositories.upsert_draft(
        db,
        project_id,
        content_json=content,
        checklist_json=checklist,
        source_chunks_json=draft.source_chunks_json,
    )
    if payload.status is not None:
        repositories.update_project(db, project, {"status": payload.status})
    else:
        mark_draft_dirty(db, project)
    # "Duyệt khung" và các chuyển stage khác từ editor: lưu chỉnh sửa + tiến stage 1 bước.
    if payload.stage is not None:
        set_stage(db, project, payload.stage)

    return DraftOut(
        project_id=project_id,
        draft=content,
        checklist=checklist,
        source_chunks=draft.source_chunks_json,
        status=project.status,
        stage=project.stage,
    )


@router.post("/{project_id}/checklist", response_model=list)
async def recompute_checklist(project_id: int, db: DbDep, user: UserDep) -> list:
    """Chạy lại checklist rule-based trên draft hiện tại."""
    project = get_owned(db, project_id, user)
    draft = repositories.get_draft(db, project_id)
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chưa có draft")
    checklist = run_checklist(draft.content_json, build_context(project))
    repositories.upsert_draft(
        db,
        project_id,
        content_json=draft.content_json,
        checklist_json=checklist,
        source_chunks_json=draft.source_chunks_json,
    )
    return checklist
