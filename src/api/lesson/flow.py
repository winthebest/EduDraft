"""Flow tạo giáo án theo bước: khung -> đề xuất -> chọn -> sinh học liệu -> duyệt -> đồng bộ."""

from __future__ import annotations

import re
import time
from typing import Any

from fastapi import APIRouter, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from src.api.deps import DbDep, QuotaUserDep, UserDep
from src.api.lesson.common import (
    build_context,
    get_owned,
    logger,
    mark_draft_dirty,
    retrieve_or_degrade,
    set_stage,
)
from src.models.db_models import Draft
from src.models.schemas import (
    ApproveMaterialRequest,
    GenerateMaterialIn,
    GenerateMaterialsResponse,
    MaterialResponse,
    ProposeMaterialsResponse,
    ReviewSkeletonResponse,
    SelectionsResponse,
    SelectionsUpdate,
    SkeletonResponse,
    SyncResponse,
    UpdateMaterialRequest,
)
from src.services import citations, generator
from src.services.assemble import assemble_giaoan
from src.services.rich_text import is_rich
from src.storage import repositories
from src.storage.database import SessionLocal

router = APIRouter(prefix="/projects", tags=["projects"])


# --- Chữ ký phụ thuộc (cảnh báo dây chuyền khung -> học liệu -> đồng bộ) --------------------
# Học liệu sinh từ KHUNG (a/b/c của mỗi hoạt động). Nếu sau đó GV sửa khung thì học liệu cũ có
# thể không còn khớp -> ta "đóng dấu" chữ ký khung tại lúc sinh học liệu, và chữ ký tập học liệu
# đã duyệt tại lúc đồng bộ. FE tự tính lại chữ ký hiện tại bằng ĐÚNG cách dưới đây (chuỗi thường,
# không hash) để so -> lệch thì hiện banner "cần cập nhật". Giữ định dạng đơn giản để 2 phía khớp.
def _sig_text(value: Any) -> str:
    """Text để TÍNH CHỮ KÝ từ 1 ô a/b/c: ô rich text (RTE) bỏ tag + gộp khoảng trắng
    để đổi ĐỊNH DẠNG (đậm/màu/list) không bị coi là "khung đổi"; đổi NỘI DUNG vẫn bắt được.

    Thuật toán CỐ Ý đơn giản (regex bỏ tag + 6 entity + gộp space) — KHÔNG dùng
    html_to_text/bs4 — để FE (Editor.jsx `sigText`) lặp lại được Y HỆT từng ký tự.
    """
    s = "" if value is None else str(value)
    if is_rich(s):
        s = re.sub(r"<[^>]*>", " ", s)
        for ent, ch in (
            ("&nbsp;", " "),
            ("&lt;", "<"),
            ("&gt;", ">"),
            ("&quot;", '"'),
            ("&#39;", "'"),
            ("&amp;", "&"),
        ):
            s = s.replace(ent, ch)
        s = re.sub(r"\s+", " ", s)
    return s.strip()


def _skel_sig(content: dict) -> str:
    """Chữ ký khung mà nội dung học liệu phụ thuộc (phase_id + a/b/c từng hoạt động)."""
    parts = []
    for s in content.get("procedure") or []:
        parts.append(
            "|".join(
                [
                    str(s.get("phase_id", "")),
                    _sig_text(s.get("muc_tieu")),
                    _sig_text(s.get("noi_dung")),
                    _sig_text(s.get("san_pham")),
                ]
            )
        )
    return "§".join(parts)


def _phase_sigs(content: dict) -> dict[str, str]:
    """{phase_id: "id:rev,…"} của học liệu ĐÃ DUYỆT theo từng hoạt động.

    Stamp vào ``draft._sync_phase_sigs`` lúc đồng bộ. Re-sync: hoạt động có chữ ký KHÔNG đổi
    -> giữ nguyên d) hiện tại (không đè mẫu, không AI viết lại) — bảo vệ phần GV sửa tay.
    """
    sigs: dict[str, list[str]] = {}
    for m in content.get("generated_materials") or []:
        if m.get("approved"):
            sigs.setdefault(str(m.get("phase_id", "")), []).append(f"{m.get('id', '')}:{int(m.get('rev', 0) or 0)}")
    return {pid: ",".join(sorted(v)) for pid, v in sigs.items()}


def _sync_sig(approved: list[dict]) -> str:
    """Chữ ký tập học liệu ĐÃ DUYỆT (id + số lần sửa) tại thời điểm đồng bộ."""
    return ",".join(sorted(f"{m.get('id', '')}:{int(m.get('rev', 0) or 0)}" for m in approved))


def _project_documents(db: Session, project_id: int) -> list[dict]:
    return [
        {"id": d.id, "project_id": project_id, "filename": d.filename, "content": d.content}
        for d in repositories.list_documents(db, project_id)
    ]


@router.post("/{project_id}/generate-skeleton", response_model=SkeletonResponse)
async def generate_skeleton(project_id: int, db: DbDep, user: QuotaUserDep) -> SkeletonResponse:
    """Bước 2 (flow) — sinh CHỈ khung giáo án (mục tiêu + thiết bị dự kiến + tiến trình).

    Lưu khung vào draft (merge, giữ các phần cũ nếu có) và chuyển stage -> skeleton. Học
    liệu/quiz để các bước sau. retrieve + LLM blocking -> đẩy threadpool (không chặn event loop).
    """
    project = get_owned(db, project_id, user)
    documents = _project_documents(db, project_id)  # list[dict] — dữ liệu thuần, không giữ ORM
    context = build_context(project)  # dict thuần
    # Nhả kết nối DB TRƯỚC khi gọi LLM (~40s). _run chỉ dùng dict nên không cần DB; trả kết
    # nối về pool ngay giúp request khác (nhiều user) không bị cạn/chờ kết nối trong lúc chờ LLM.
    db.close()

    def _run() -> tuple[list, dict, bool]:
        srcs = retrieve_or_degrade(documents, context)
        skel, mock = generator.generate_skeleton(context, srcs)
        # Citation (Method B): gắn nguồn bám nhất cho từng ô + chấm căn cứ + danh sách nguồn khung (C).
        proc = skel.get("procedure") or []
        citations.attach_activity_sources(proc, project_id=project_id)
        citations.judge_citation_faithfulness(proc)
        skel["khung_sources"] = citations.summarize_khung_sources(srcs)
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

    # Mở session MỚI để ghi (kết nối cũ đã trả về pool suốt lúc gọi LLM).
    with SessionLocal() as wdb:
        project = get_owned(wdb, project_id, user)
        # Merge khung vào draft hiện có (nếu GV chạy lại): ghi đè khóa khung, giữ phần khác.
        existing = repositories.get_draft(wdb, project_id)
        content = dict(existing.content_json or {}) if existing else {}
        content.update(skeleton)
        repositories.upsert_draft(
            wdb,
            project_id,
            content_json=content,
            checklist_json=(existing.checklist_json if existing else []),
            source_chunks_json=sources,
        )
        mark_draft_dirty(wdb, project)
        set_stage(wdb, project, "skeleton")
        stage = project.stage

    return SkeletonResponse(
        project_id=project_id,
        draft=content,
        stage=stage,
        used_mock=used_mock,
        elapsed_seconds=elapsed,
    )


@router.post("/{project_id}/skeleton/outline", response_model=SkeletonResponse)
async def generate_skeleton_outline(project_id: int, db: DbDep, user: QuotaUserDep) -> SkeletonResponse:
    """Nấc 2 — ĐỢT 1: sinh KHUNG NHẸ (cấu trúc + mục tiêu, CHƯA b/c) để FE hiện khung NGAY,
    rồi gọi /skeleton/details điền chi tiết. Merge vào draft + stage -> skeleton như bản đủ."""
    project = get_owned(db, project_id, user)
    documents = _project_documents(db, project_id)
    context = build_context(project)
    db.close()

    def _run() -> tuple[list, dict, bool]:
        srcs = retrieve_or_degrade(documents, context)
        skel, mock = generator.generate_skeleton_outline(context, srcs)
        # Outline chưa có b/c -> chỉ gắn nguồn cấp khung (C); trích dẫn từng hoạt động (B)
        # tính ở bước /skeleton/details khi đã có nội dung.
        skel["khung_sources"] = citations.summarize_khung_sources(srcs)
        return srcs, skel, mock

    started = time.perf_counter()
    sources, skeleton, used_mock = await run_in_threadpool(_run)
    elapsed = round(time.perf_counter() - started, 2)
    logger.info("skeleton-outline: project=%d trong %.2fs (used_mock=%s)", project_id, elapsed, used_mock)

    with SessionLocal() as wdb:
        project = get_owned(wdb, project_id, user)
        existing = repositories.get_draft(wdb, project_id)
        content = dict(existing.content_json or {}) if existing else {}
        content.update(skeleton)
        repositories.upsert_draft(
            wdb,
            project_id,
            content_json=content,
            checklist_json=(existing.checklist_json if existing else []),
            source_chunks_json=sources,
        )
        mark_draft_dirty(wdb, project)
        set_stage(wdb, project, "skeleton")
        stage = project.stage

    return SkeletonResponse(
        project_id=project_id,
        draft=content,
        stage=stage,
        used_mock=used_mock,
        elapsed_seconds=elapsed,
    )


@router.post("/{project_id}/skeleton/details", response_model=SkeletonResponse)
async def fill_skeleton_details(project_id: int, db: DbDep, user: QuotaUserDep) -> SkeletonResponse:
    """Nấc 2 — ĐỢT 2: điền b) nội dung + c) sản phẩm cho mọi hoạt động (1 call), merge theo
    phase_id vào draft hiện có. Cần đã có outline (draft). Lỗi/không key -> giữ nguyên outline."""
    project = get_owned(db, project_id, user)
    draft, outline = _draft_content_or_404(db, project_id)
    context = build_context(project)
    src_chunks = list(draft.source_chunks_json or [])
    db.close()

    def _run() -> tuple[dict, bool]:
        return generator.fill_skeleton_details(context, outline, src_chunks)

    started = time.perf_counter()
    details, used_mock = await run_in_threadpool(_run)
    elapsed = round(time.perf_counter() - started, 2)
    detail_map = {d.get("phase_id"): d for d in (details.get("procedure") or []) if d.get("phase_id")}
    logger.info(
        "skeleton-details: project=%d trong %.2fs (used_mock=%s, %d/%d hoạt động điền)",
        project_id,
        elapsed,
        used_mock,
        len(detail_map),
        len(outline.get("procedure") or []),
    )

    with SessionLocal() as wdb:
        project = get_owned(wdb, project_id, user)
        existing = repositories.get_draft(wdb, project_id)
        content = dict(existing.content_json or {}) if existing else {}
        # Merge-key: chỉ điền b/c vào đúng hoạt động theo phase_id, giữ nguyên phần GV đã sửa.
        proc = [dict(s) for s in (content.get("procedure") or [])]
        for s in proc:
            d = detail_map.get(s.get("phase_id"))
            if not d:
                continue
            for k in ("muc_tieu", "noi_dung", "san_pham"):
                if d.get(k):
                    s[k] = d[k]
        checklist = existing.checklist_json if existing else []
        src_json = existing.source_chunks_json if existing else []
        stage = project.stage

    # Citation (Method B): giờ ô đã có b/c -> truy hồi ngược gắn nguồn + chấm căn cứ (blocking -> threadpool).
    def _cite() -> None:
        citations.attach_activity_sources(proc, project_id=project_id)
        citations.judge_citation_faithfulness(proc)

    await run_in_threadpool(_cite)
    content["procedure"] = proc

    with SessionLocal() as wdb:
        repositories.upsert_draft(
            wdb,
            project_id,
            content_json=content,
            checklist_json=checklist,
            source_chunks_json=src_json,
        )

    return SkeletonResponse(
        project_id=project_id,
        draft=content,
        stage=stage,
        used_mock=used_mock,
        elapsed_seconds=elapsed,
    )


@router.post("/{project_id}/propose-materials", response_model=ProposeMaterialsResponse)
async def propose_materials(project_id: int, db: DbDep, user: QuotaUserDep) -> ProposeMaterialsResponse:
    """Bước 3 (flow) — AI đề xuất loại học liệu cho từng hoạt động (chưa sinh nội dung).

    Cần đã có khung (draft.procedure). Lưu vào draft.content_json['material_proposals'] và
    chuyển stage -> proposed. GV chọn ở Bước 4 (PUT /selections).
    """
    project = get_owned(db, project_id, user)
    draft = repositories.get_draft(db, project_id)
    skeleton = dict(draft.content_json or {}) if draft else {}
    if not skeleton.get("procedure"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Chưa có khung giáo án. Hãy tạo khung (generate-skeleton) trước.",
        )

    documents = _project_documents(db, project_id)
    context = build_context(project)
    db.close()  # nhả kết nối DB trong lúc gọi LLM (_run chỉ dùng dict)

    def _run() -> tuple[dict, bool]:
        srcs = retrieve_or_degrade(documents, context)
        return generator.propose_materials(context, skeleton, srcs)

    proposals, used_mock = await run_in_threadpool(_run)

    skeleton["material_proposals"] = proposals
    with SessionLocal() as wdb:
        project = get_owned(wdb, project_id, user)
        draft = repositories.get_draft(wdb, project_id)
        repositories.upsert_draft(
            wdb,
            project_id,
            content_json=skeleton,
            checklist_json=(draft.checklist_json if draft else []),
            source_chunks_json=(draft.source_chunks_json if draft else []),
        )
        mark_draft_dirty(wdb, project)
        set_stage(wdb, project, "proposed")
        stage = project.stage
    logger.info(
        "propose-materials: project=%d (used_mock=%s, %d hoạt động có đề xuất)",
        project_id,
        used_mock,
        len(proposals),
    )
    return ProposeMaterialsResponse(project_id=project_id, proposals=proposals, stage=stage, used_mock=used_mock)


@router.post("/{project_id}/review-skeleton", response_model=ReviewSkeletonResponse)
async def review_skeleton(project_id: int, db: DbDep, user: UserDep) -> ReviewSkeletonResponse:
    """Gác cổng khung (ca ngữ nghĩa) — LLM kiểm khung có phải kế hoạch bài dạy hợp lệ không.

    Chặn nội dung lạc đề / vô nghĩa / thô tục mà luật đếm ký tự ở FE không bắt được. KHÔNG
    đổi stage (chỉ là cổng trước khi GV duyệt). Fail-open nếu LLM hỏng (xem generator). Dùng
    UserDep (không tính quota) vì đây là cổng kiểm, không phải lượt sinh nội dung.
    """
    project = get_owned(db, project_id, user)
    draft = repositories.get_draft(db, project_id)
    skeleton = dict(draft.content_json or {}) if draft else {}
    if not skeleton.get("procedure"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Chưa có khung giáo án. Hãy tạo khung (generate-skeleton) trước.",
        )
    context = build_context(project)
    db.close()  # cổng kiểm không ghi DB -> nhả kết nối trong lúc gọi LLM
    ok, issues = await run_in_threadpool(generator.review_skeleton, context, skeleton)
    logger.info("review-skeleton: project=%d ok=%s (%d cờ)", project_id, ok, len(issues))
    return ReviewSkeletonResponse(project_id=project_id, ok=ok, issues=issues)


@router.put("/{project_id}/selections", response_model=SelectionsResponse)
async def update_selections(project_id: int, payload: SelectionsUpdate, db: DbDep, user: UserDep) -> SelectionsResponse:
    """Bước 4 (flow) — lưu lựa chọn học liệu của GV (không gọi LLM).

    ``selections`` thay thế toàn bộ map cũ (FE gửi đầy đủ). ``stage`` (tùy chọn) cho phép
    tiến sang configured khi GV bấm 'Tiếp tục'.
    """
    project = get_owned(db, project_id, user)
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
    mark_draft_dirty(db, project)
    if payload.stage is not None:
        set_stage(db, project, payload.stage)
    return SelectionsResponse(project_id=project_id, selections=payload.selections, stage=project.stage)


@router.post("/{project_id}/generate-materials", response_model=GenerateMaterialsResponse)
async def generate_materials(project_id: int, db: DbDep, user: QuotaUserDep) -> GenerateMaterialsResponse:
    """Bước 6 (flow) — sinh nội dung CHỈ các học liệu GV đã chọn (theo type + config).

    Đọc material_proposals + selections trong draft. Mỗi học liệu đã chọn -> 1 call sinh
    (bản HS + bản GV). Lưu vào draft['generated_materials'], chuyển stage -> generated.
    """
    project = get_owned(db, project_id, user)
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

    documents = _project_documents(db, project_id)
    context = build_context(project)
    db.close()  # nhả kết nối DB trong lúc sinh học liệu (nhiều call LLM, _run chỉ dùng dict)

    def _run() -> tuple[list[dict], bool]:
        srcs = retrieve_or_degrade(documents, context)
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
                    "rev": 0,  # số lần GV sửa tay — phục vụ chữ ký đồng bộ (_sync_sig)
                }
            )
        return out, any_mock

    started = time.perf_counter()
    materials, used_mock = await run_in_threadpool(_run)
    elapsed = round(time.perf_counter() - started, 2)

    content["generated_materials"] = materials
    # Đóng dấu chữ ký KHUNG tại lúc sinh -> sửa khung sau này sẽ lệch -> FE cảnh báo dây chuyền.
    content["_mat_skel_sig"] = _skel_sig(content)
    with SessionLocal() as wdb:
        project = get_owned(wdb, project_id, user)
        draft = repositories.get_draft(wdb, project_id)
        repositories.upsert_draft(
            wdb,
            project_id,
            content_json=content,
            checklist_json=(draft.checklist_json if draft else []),
            source_chunks_json=(draft.source_chunks_json if draft else []),
        )
        mark_draft_dirty(wdb, project)
        set_stage(wdb, project, "generated")
        stage = project.stage
    logger.info(
        "generate-materials: project=%d sinh %d học liệu trong %.2fs (used_mock=%s)",
        project_id,
        len(materials),
        elapsed,
        used_mock,
    )
    return GenerateMaterialsResponse(project_id=project_id, materials=materials, stage=stage, used_mock=used_mock)


@router.post("/{project_id}/generate-material", response_model=GenerateMaterialsResponse)
async def generate_one_material(
    project_id: int, payload: GenerateMaterialIn, db: DbDep, user: QuotaUserDep
) -> GenerateMaterialsResponse:
    """Streaming học liệu — sinh MỘT học liệu đã chọn (FE gọi tuần tự -> mỗi card hiện dần).

    Dùng source_chunks đã lưu ở draft (KHÔNG re-retrieve mỗi lần -> không tốn thêm embedding).
    Trả CẢ danh sách generated_materials hiện có (đã thêm cái mới) để FE cập nhật trực tiếp.
    """
    project = get_owned(db, project_id, user)
    draft, content = _draft_content_or_404(db, project_id)
    step = next(
        (s for s in (content.get("procedure") or []) if s.get("phase_id") == payload.phase_id),
        None,
    )
    prop = next(
        (
            p
            for p in (content.get("material_proposals") or {}).get(payload.phase_id, [])
            if p.get("id") == payload.proposal_id
        ),
        None,
    )
    if step is None or prop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy hoạt động/đề xuất.")
    sel = (content.get("selections") or {}).get(payload.phase_id, {}).get(payload.proposal_id, {})
    config = sel.get("config") or {}
    src_chunks = list(draft.source_chunks_json or [])  # chunks đã lưu -> không re-retrieve
    context = build_context(project)
    db.close()

    def _run() -> tuple[dict, bool]:
        return generator.generate_material(prop["type"], context, step, config, src_chunks)

    data, used_mock = await run_in_threadpool(_run)
    material = {
        "id": prop["id"],
        "phase_id": payload.phase_id,
        "type": prop["type"],
        "title": prop.get("label", ""),
        "student_view": data["student_view"],
        "teacher_view": data["teacher_view"],
        "approved": False,
        "rev": 0,
    }

    with SessionLocal() as wdb:
        project = get_owned(wdb, project_id, user)
        existing = repositories.get_draft(wdb, project_id)
        content = dict(existing.content_json or {}) if existing else {}
        # Thay theo id (nếu sinh lại) rồi thêm -> giữ per-item, không nhân đôi.
        mats = [m for m in (content.get("generated_materials") or []) if m.get("id") != material["id"]]
        mats.append(material)
        content["generated_materials"] = mats
        content["_mat_skel_sig"] = _skel_sig(content)
        repositories.upsert_draft(
            wdb,
            project_id,
            content_json=content,
            checklist_json=(existing.checklist_json if existing else []),
            source_chunks_json=(existing.source_chunks_json if existing else []),
        )
        mark_draft_dirty(wdb, project)
        set_stage(wdb, project, "generated")  # +1 từ configured; các lần sau no-op
        stage = project.stage

    return GenerateMaterialsResponse(project_id=project_id, materials=mats, stage=stage, used_mock=used_mock)


def _draft_content_or_404(db: Session, project_id: int) -> tuple:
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
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy học liệu.")
    return materials, idx


def _save_materials(db: Session, project_id: int, draft: Draft, content: dict, materials: list) -> None:
    content["generated_materials"] = materials
    project = draft.project
    repositories.upsert_draft(
        db,
        project_id,
        content_json=content,
        checklist_json=draft.checklist_json,
        source_chunks_json=draft.source_chunks_json,
    )
    mark_draft_dirty(db, project)


@router.put("/{project_id}/materials/{material_id}/approve", response_model=MaterialResponse)
async def approve_material(
    project_id: int,
    material_id: str,
    payload: ApproveMaterialRequest,
    db: DbDep,
    user: UserDep,
) -> MaterialResponse:
    """Bước 7 (flow) — GV duyệt / bỏ duyệt 1 học liệu (không gọi LLM)."""
    get_owned(db, project_id, user)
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

    Mặc định reset approved=False (nội dung đổi -> GV rà & duyệt lại). ``keep_approved``
    dùng cho đường sửa TẠI PHỤ LỤC màn Đồng bộ: giữ approved để bài không rơi khỏi phụ lục.
    """
    get_owned(db, project_id, user)
    draft, content = _draft_content_or_404(db, project_id)
    materials, idx = _find_material(content, material_id)
    materials[idx] = {
        **materials[idx],
        "student_view": payload.student_view,
        "teacher_view": payload.teacher_view,
        "approved": bool(materials[idx].get("approved")) if payload.keep_approved else False,
        # Tăng rev mỗi lần sửa -> giáo án đã đồng bộ sẽ "lệch" so với học liệu (cảnh báo đồng bộ lại).
        "rev": int(materials[idx].get("rev", 0) or 0) + 1,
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
    project = get_owned(db, project_id, user)
    draft, content = _draft_content_or_404(db, project_id)
    approved = [m for m in (content.get("generated_materials") or []) if m.get("approved")]
    if not approved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Chưa duyệt học liệu nào. Hãy duyệt ít nhất một học liệu trước khi đồng bộ.",
        )

    documents = _project_documents(db, project_id)
    context = build_context(project)

    # ĐỒNG BỘ LẠI THÔNG MINH: đã từng sync (_sync_phase_sigs có) -> hoạt động nào chữ ký
    # học liệu không đổi VÀ d) đang có nội dung thì GIỮ NGUYÊN d) (kể cả bản GV sửa tay);
    # chỉ hoạt động có học liệu đổi mới bị assemble + AI viết lại. Lần sync đầu: viết tất.
    prev_phase_sigs = content.get("_sync_phase_sigs") or {}
    cur_phase_sigs = _phase_sigs(content)
    preserve: set[str] = set()
    if prev_phase_sigs:
        for s in content.get("procedure") or []:
            pid = str(s.get("phase_id", ""))
            if (
                cur_phase_sigs.get(pid, "") == prev_phase_sigs.get(pid, "")
                and (s.get("to_chuc_thuc_hien") or "").strip()
            ):
                preserve.add(pid)

    def _run() -> tuple[dict, bool]:
        srcs = retrieve_or_degrade(documents, context)
        assembled = assemble_giaoan(content, preserve_phases=preserve)
        return generator.enrich_to_chuc(context, assembled, srcs, skip_phases=preserve)

    synced, used_fallback = await run_in_threadpool(_run)
    # Đóng dấu lại 2 chữ ký theo trạng thái SAU đồng bộ -> ngay sau sync KHÔNG bị coi là "lệch".
    synced["_mat_skel_sig"] = _skel_sig(synced)
    synced["_sync_mat_sig"] = _sync_sig([m for m in (synced.get("generated_materials") or []) if m.get("approved")])
    synced["_sync_phase_sigs"] = cur_phase_sigs
    repositories.upsert_draft(
        db,
        project_id,
        content_json=synced,
        checklist_json=draft.checklist_json,
        source_chunks_json=draft.source_chunks_json,
    )
    mark_draft_dirty(db, project)
    set_stage(db, project, "synced")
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
