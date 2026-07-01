"""Sinh giáo án (LangGraph), đánh giá, precheck, sinh lại field/phiếu, draft + checklist."""
from __future__ import annotations

import json
import time

from fastapi import APIRouter, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse

from src.agents.graph import run_generator, stream_generator
from src.api.deps import DbDep, QuotaUserDep, UserDep
from src.api.lesson.common import build_context, get_owned, get_readable, logger, set_stage
from src.config import get_settings
from src.meminfo import peak_rss_mb
from src.models.db_models import LessonProject
from src.models.schemas import (
    DraftOut,
    DraftUpdate,
    EvaluateResponse,
    FlagFeedbackRequest,
    FlagFeedbackResponse,
    GeneratePhanCapResponse,
    GeneratePhieuRequest,
    GeneratePhieuResponse,
    GenerateResponse,
    PrecheckResponse,
    RegenerateFieldRequest,
    RegenerateFieldResponse,
)
from src.services import evaluator, generator
from src.services.checklist import run_checklist
from src.services.precheck import run_precheck
from src.services.retrieval import retrieve_documents
from src.storage import repositories
from src.storage.database import SessionLocal

router = APIRouter(prefix="/projects", tags=["projects"])


def _project_documents(db, project_id: int) -> list[dict]:
    return [
        {"id": d.id, "project_id": project_id, "filename": d.filename, "content": d.content}
        for d in repositories.list_documents(db, project_id)
    ]


def _draft_content_or_404(db, project_id: int) -> tuple:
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
async def evaluate_lesson(project_id: int, db: DbDep, user: QuotaUserDep) -> EvaluateResponse:
    """Bước Kiểm tra — chấm chất lượng giáo án sau khi sinh.

    Gồm rule checks tất định (fail = chặn Hoàn tất) + LLM judge 3 trục mềm (tư vấn).
    Lưu kết quả vào draft['evaluation'] để hiển thị lại khi tải trang.
    """
    project = get_owned(db, project_id, user)
    draft, content = _draft_content_or_404(db, project_id)
    sources = draft.source_chunks_json or []
    # judge gọi LLM (blocking) -> đẩy threadpool để không chặn event loop (như /generate).
    result = await run_in_threadpool(
        evaluator.evaluate, content, build_context(project), sources
    )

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
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Chưa kiểm tra chất lượng."
        )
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
    return FlagFeedbackResponse(
        project_id=project_id, flag_id=payload.flag_id, status=payload.status, feedback=fb
    )


@router.post("/{project_id}/generate", response_model=GenerateResponse)
async def generate(project_id: int, db: DbDep, user: QuotaUserDep) -> GenerateResponse:
    """Chạy LangGraph generator (blocking) -> lưu draft + checklist."""
    project = get_owned(db, project_id, user)
    documents = _project_documents(db, project_id)

    started = time.perf_counter()
    logger.info("generate: project=%d BẮT ĐẦU, peak RSS = %.1f MB", project_id, peak_rss_mb())
    # run_generator là blocking (OCR/embed/LLM). Đẩy ra threadpool để KHÔNG chặn
    # event loop -> /health vẫn trả lời -> Render không tưởng nhầm app chết rồi kill (502).
    # Graph fail-soft (mỗi node trả fallback khi LLM lỗi) nên hiếm khi raise; nhưng lỗi BẤT
    # NGỜ (không phải LLM) sẽ làm mất cả mẻ -> chặn để trả lỗi 503 thân thiện (FE cho thử lại).
    try:
        result = await run_in_threadpool(run_generator, build_context(project), documents)
    except Exception as exc:  # noqa: BLE001 - gom mọi lỗi bất ngờ để không 500 thô
        logger.exception("generate: project=%d THẤT BẠI bất ngờ", project_id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Sinh giáo án thất bại tạm thời, vui lòng thử lại.",
        ) from exc
    elapsed = round(time.perf_counter() - started, 2)
    logger.info(
        "generate: project=%d trong %.2fs (used_mock=%s, %d nguồn), peak RSS = %.1f MB",
        project_id,
        elapsed,
        result["used_mock"],
        len(documents),
        peak_rss_mb(),
    )

    _persist_generated(db, project, result)

    return GenerateResponse(
        project_id=project_id,
        draft=result["draft"],
        checklist=result["checklist"],
        source_chunks=result["source_chunks"],
        warnings=result["warnings"],
        used_mock=result["used_mock"],
        elapsed_seconds=elapsed,
    )


def _persist_generated(db, project: LessonProject, result: dict) -> None:
    """Lưu draft + checklist sau khi sinh và cập nhật stage/status (dùng chung stream & non-stream)."""
    repositories.upsert_draft(
        db,
        project.id,
        content_json=result["draft"],
        checklist_json=result["checklist"],
        source_chunks_json=result["source_chunks"],
    )
    updates: dict = {}
    if project.status == "exported":
        updates["status"] = "draft"
    # Đường tắt sinh đủ (one-shot): đặt thẳng stage='synced' — bỏ qua ràng buộc tiến-1-bước.
    if project.stage not in ("synced", "checked", "exported"):
        updates["stage"] = "synced"
    if updates:
        repositories.update_project(db, project, updates)


@router.post("/{project_id}/generate/stream")
async def generate_stream(project_id: int, db: DbDep, user: QuotaUserDep) -> StreamingResponse:
    """One-shot có TIẾN TRÌNH THẬT qua Server-Sent Events (SSE).

    Phát ``event: stage`` mỗi mốc pipeline (retrieve/core/extras/checklist/regen) để FE hiện
    đúng bước thay vì đoán theo giờ; kết bằng ``event: done`` (kèm draft đã lưu) hoặc
    ``event: error``. Lỗi giữa chừng vẫn lưu phần đã sinh (``ok=false``) -> không mất mẻ.
    """
    project = get_owned(db, project_id, user)
    documents = _project_documents(db, project_id)
    context = build_context(project)
    # Chụp lại trạng thái cần cho việc lưu (lưu chạy trong session RIÊNG ở threadpool, xem dưới).
    prev_status, prev_stage = project.status, project.stage

    def _sse(event: str, data: dict) -> str:
        return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

    def event_stream():
        started = time.perf_counter()
        logger.info("generate-stream: project=%d BẮT ĐẦU", project_id)
        final: dict | None = None
        try:
            for ev in stream_generator(context, documents):
                if ev["type"] == "stage":
                    yield _sse("stage", {"stage": ev["stage"], "regen": ev.get("regen")})
                elif ev["type"] == "result":
                    final = ev
                elif ev["type"] == "error":
                    yield _sse("error", {"detail": ev["detail"]})
                    return
        except Exception:  # noqa: BLE001 - không để lỗi làm treo SSE; báo lỗi thân thiện
            logger.exception("generate-stream: project=%d THẤT BẠI bất ngờ", project_id)
            yield _sse("error", {"detail": "Sinh giáo án thất bại tạm thời, vui lòng thử lại."})
            return

        if final is None or not final.get("draft"):
            yield _sse("error", {"detail": "Sinh giáo án thất bại tạm thời, vui lòng thử lại."})
            return

        elapsed = round(time.perf_counter() - started, 2)
        # StreamingResponse lặp generator này trong THREADPOOL -> dùng session riêng (không
        # tái dùng session request để tránh đụng SQLAlchemy cross-thread). Nạp lại project theo id.
        try:
            with SessionLocal() as wdb:
                proj = wdb.get(LessonProject, project_id)
                if proj is not None:
                    proj.status, proj.stage = prev_status, prev_stage  # đồng bộ ảnh chụp đầu vào
                    _persist_generated(wdb, proj, final)
        except Exception:  # noqa: BLE001 - lưu lỗi vẫn trả nội dung cho FE (FE có thể lưu lại sau)
            logger.exception("generate-stream: project=%d LƯU draft lỗi", project_id)

        logger.info(
            "generate-stream: project=%d xong trong %.2fs (ok=%s, used_mock=%s)",
            project_id, elapsed, final.get("ok", True), final["used_mock"],
        )
        yield _sse("done", {
            "project_id": project_id,
            "draft": final["draft"],
            "checklist": final["checklist"],
            "source_chunks": final["source_chunks"],
            "warnings": final["warnings"],
            "used_mock": final["used_mock"],
            "elapsed_seconds": elapsed,
            "ok": final.get("ok", True),
        })

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )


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
    project = get_owned(db, project_id, user)
    documents = _project_documents(db, project_id)
    context = build_context(project)
    sources = retrieve_documents(documents, context, top_k=get_settings().rag_top_k)
    items, used_mock = generator.generate_phieu(context, payload.model_dump(), sources)
    return GeneratePhieuResponse(items=items, used_mock=used_mock)


@router.post("/{project_id}/generate-phan-cap", response_model=GeneratePhanCapResponse)
async def generate_phan_cap(
    project_id: int, payload: GeneratePhieuRequest, db: DbDep, user: QuotaUserDep
) -> GeneratePhanCapResponse:
    """Sinh phân cấp 3 mức cho hoạt động Luyện tập (từ editor) — không lưu, trả FE ghép."""
    project = get_owned(db, project_id, user)
    documents = _project_documents(db, project_id)
    context = build_context(project)
    sources = retrieve_documents(documents, context, top_k=get_settings().rag_top_k)
    phan_cap, used_mock = generator.generate_phan_cap(context, payload.model_dump(), sources)
    return GeneratePhanCapResponse(phan_cap=phan_cap, used_mock=used_mock)


@router.get("/{project_id}/draft", response_model=DraftOut)
async def get_draft(project_id: int, db: DbDep, user: UserDep) -> DraftOut:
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
        status=draft.status,
        stage=project.stage,
    )


@router.put("/{project_id}/draft", response_model=DraftOut)
async def update_draft(
    project_id: int, payload: DraftUpdate, db: DbDep, user: UserDep
) -> DraftOut:
    """Lưu chỉnh sửa từ editor: merge module được gửi vào draft hiện tại."""
    project = get_owned(db, project_id, user)
    draft = repositories.get_draft(db, project_id)
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chưa có draft")

    content = dict(draft.content_json or {})
    content.update(payload.draft or {})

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
    # "Duyệt khung" và các chuyển stage khác từ editor: lưu chỉnh sửa + tiến stage 1 bước.
    if payload.stage is not None:
        set_stage(db, project, payload.stage)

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
