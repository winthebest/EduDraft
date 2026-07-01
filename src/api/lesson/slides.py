"""Tool Tạo slide bằng AI: sinh slide plan (LLM) + input dán-được cho AI tạo slide ngoài."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from fastapi.concurrency import run_in_threadpool

from src.api.deps import DbDep, QuotaUserDep, UserDep
from src.api.lesson.common import build_context, get_owned, get_readable, logger
from src.models.schemas import SlideInputResponse, SlidePlanResponse
from src.services import slides as slides_service
from src.storage import repositories

router = APIRouter(prefix="/projects", tags=["projects"])


@router.post("/{project_id}/slide-plan", response_model=SlidePlanResponse)
async def create_slide_plan(
    project_id: int, db: DbDep, user: QuotaUserDep, force: bool = False
) -> SlidePlanResponse:
    """Sinh slide plan (kịch bản slide) từ giáo án và lưu vào draft để FE sửa/xuất.

    ``force=False`` (mặc định): nếu đã có plan lưu trong draft -> trả thẳng, KHÔNG gọi LLM
    (mở lại dialog tức thì). ``force=True``: bỏ qua cache, sinh lại bằng LLM ("Tạo lại").
    """
    project = get_owned(db, project_id, user)
    draft = repositories.get_draft(db, project_id)
    if draft is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Chưa có giáo án để tạo slide."
        )
    content = dict(draft.content_json or {})
    cached = content.get("slide_plan")
    if cached and not force:
        plan, used_mock, regenerated = cached, bool(content.get("slide_plan_used_mock")), False
    else:
        # LLM blocking -> threadpool (như /generate) để không chặn event loop.
        plan, used_mock = await run_in_threadpool(
            slides_service.generate_slide_plan, build_context(project), content
        )
        content["slide_plan"] = plan
        content["slide_plan_used_mock"] = used_mock
        repositories.upsert_draft(
            db,
            project_id,
            content_json=content,
            checklist_json=draft.checklist_json,
            source_chunks_json=draft.source_chunks_json,
        )
        regenerated = True
    ctx = build_context(project)
    logger.info("slide-plan: project=%d -> %d slide (used_mock=%s, regenerated=%s)",
                project_id, len(plan.get("slides", [])), used_mock, regenerated)
    return SlidePlanResponse(
        project_id=project_id,
        slide_plan=plan,
        markdown=slides_service.to_markdown(ctx, plan),
        prompt=slides_service.to_prompt(ctx, plan),
        apps=slides_service.SLIDE_APPS,
        used_mock=used_mock,
    )


@router.get("/{project_id}/slide-input", response_model=SlideInputResponse)
async def slide_input(project_id: int, db: DbDep, user: UserDep) -> SlideInputResponse:
    """Đọc lại input dán-được (Markdown + prompt) từ slide plan đã lưu — không gọi LLM.

    Chưa có plan -> dựng plan mẫu tất định để vẫn có input.
    """
    project, _ = get_readable(db, project_id, user)
    draft = repositories.get_draft(db, project_id)
    if draft is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Chưa có giáo án để tạo slide."
        )
    ctx = build_context(project)
    content = draft.content_json or {}
    plan = content.get("slide_plan") or slides_service.mock_slide_plan(ctx, content)
    return SlideInputResponse(
        project_id=project_id,
        markdown=slides_service.to_markdown(ctx, plan),
        prompt=slides_service.to_prompt(ctx, plan),
        apps=slides_service.SLIDE_APPS,
    )
