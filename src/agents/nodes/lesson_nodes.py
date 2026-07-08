"""Các node của generator graph (mục 10 / sơ đồ Agent Flow chapter-03)."""

from __future__ import annotations

import logging
from typing import Any

from src.agents.state import GenState
from src.config import get_settings
from src.observability import timed
from src.services import generator, retrieval
from src.services.checklist import (
    fixable_groups,
    lesson_needs_experiment,
    run_checklist,
)
from src.services.llm import llm_available

logger = logging.getLogger(__name__)


def _warn(state: GenState, msg: str) -> list[str]:
    warnings = list(state.get("warnings", []))
    if msg not in warnings:
        warnings.append(msg)
    return warnings


def _fallback_msg(group: str) -> str:
    """Cảnh báo khi 1 nhóm không có output LLM thật — PHÂN BIỆT 2 ca để người dùng xử đúng:

    - Có key mà nhóm vẫn fallback -> lỗi tạm thời (vd 429/timeout), output để TRỐNG -> bấm
      'Sinh lại'. - Chưa có key -> đang chạy nội dung mẫu (demo).
    """
    if llm_available():
        return f"Nhóm '{group}' lỗi tạm thời (vd quota/timeout) — CHƯA sinh được, hãy bấm 'Sinh lại'."
    return f"Nhóm '{group}' dùng nội dung mẫu (chưa cấu hình API key)."


def validate_node(state: GenState) -> dict[str, Any]:
    """Normalize context: đảm bảo list/dict mặc định, không None."""
    ctx = dict(state.get("context", {}))
    ctx.setdefault("objectives", [])
    ctx.setdefault("key_concepts", [])
    ctx.setdefault("available_materials", [])
    ctx.setdefault("classroom_context", {})
    ctx.setdefault("duration_minutes", 45)
    return {"context": ctx, "warnings": list(state.get("warnings", [])), "used_mock": False}


def retrieve_node(state: GenState) -> dict[str, Any]:
    """Lấy nguồn cho prompt bằng RAG bucket theo mục 5512.

    Chunk tài liệu (gắn content_type) -> vector search theo từng bucket (khởi động /
    kiến thức / luyện tập) -> gộp + dedup. RAG lỗi (thiếu deps/embedding) -> trả rỗng để
    generate vẫn chạy (LLM dựa vào lesson context), KHÔNG còn đổ thẳng text tài liệu.
    """
    documents = state.get("documents", []) or []
    if not documents:
        return {"sources": []}
    try:
        with timed("node=retrieve"):
            sources = retrieval.retrieve_documents(documents, state.get("context", {}), top_k=get_settings().rag_top_k)
    except Exception as exc:  # noqa: BLE001 - RAG hỏng không nên làm gãy generate
        logger.warning("RAG retrieve lỗi, sinh không kèm nguồn: %s", exc)
        sources = []
    return {"sources": sources}


def gen_core_node(state: GenState) -> dict[str, Any]:
    """Node Call 1: sinh phần lõi giáo án (mục tiêu/tiến trình) từ context + nguồn."""
    with timed("node=core"):
        core, used_mock = generator.generate_core(state.get("context", {}), state.get("sources"))
    updates: dict[str, Any] = {
        "core": core,
        "core_attempts": state.get("core_attempts", 0) + 1,
    }
    if used_mock:
        updates["used_mock"] = True
        updates["warnings"] = _warn(state, "Nhóm 'lesson core' dùng mock fallback.")
    return updates


def gen_extras_node(state: GenState) -> dict[str, Any]:
    """Sinh học liệu (Call 2) + quiz (Call 3) trong MỘT call (generator.generate_extras).

    Trước đây 2 call chạy song song -> 2 request flash đồng thời dễ đụng rate-limit khiến
    quiz rơi mock. Gộp 1 call (đầu vào chung core + sources) -> 1 request, độ trễ ≈ như cũ
    nhưng bớt 429. Tách kết quả lại thành ``materials`` + ``quiz`` để merge/export GIỮ NGUYÊN.
    """
    ctx = state.get("context", {})
    core = state.get("core", {})
    sources = state.get("sources")
    with timed("node=extras(materials+quiz gộp 1 call)"):
        extras, used_fallback = generator.generate_extras(ctx, core, sources)

    updates: dict[str, Any] = {
        "materials": {
            "slide_outline": extras.get("slide_outline", []),
            "homework": extras.get("homework", ""),
        },
        "quiz": {
            "quiz": extras.get("quiz", []),
            "answer_key": extras.get("answer_key", []),
        },
    }
    if used_fallback:
        updates["used_mock"] = True
        updates["warnings"] = _warn(state, _fallback_msg("học liệu + quiz"))
    return updates


_WARMUP_PHASE_KW = ("warm", "khởi động", "mở đầu", "mở bài", "xác định vấn đề", "ổn định")


def _is_warmup_phase(phase: str) -> bool:
    low = (phase or "").lower()
    return any(k in low for k in _WARMUP_PHASE_KW)


def merge_node(state: GenState) -> dict[str, Any]:
    """Gộp core + materials + quiz thành 1 draft (mục 10).

    Ép: hoạt động Khởi động/Mở đầu KHÔNG có phiếu học tập (xóa nếu LLM lỡ sinh).
    """
    draft: dict[str, Any] = {}
    draft.update(state.get("core", {}) or {})
    draft.update(state.get("materials", {}) or {})
    draft.update(state.get("quiz", {}) or {})
    for step in draft.get("procedure", []) or []:
        if isinstance(step, dict) and _is_warmup_phase(step.get("phase", "")):
            step["phieu_hoc_tap"] = []
    return {"draft": draft}


def checklist_node(state: GenState) -> dict[str, Any]:
    """Node kiểm tra: chạy checklist tất định trên draft đã merge để tìm lỗi sửa được."""
    checklist = run_checklist(state.get("draft", {}), state.get("context", {}))
    return {"checklist": checklist}


def regen_node(state: GenState) -> dict[str, Any]:
    """Regenerate đúng nhóm module còn fail sửa được (core/materials/quiz)."""
    groups = fixable_groups(state.get("checklist", []))
    context = state.get("context", {})
    updates: dict[str, Any] = {"regen_count": state.get("regen_count", 0) + 1}
    warnings = list(state.get("warnings", []))
    logger.info("node=regen nhóm=%s (lần %d)", ",".join(groups), updates["regen_count"])

    if "core" in groups:
        # CORE chạy trên "pro" (nặng) -> giới hạn số lần regen riêng để không bắn nhiều call
        # Pro liên tiếp dễ gây 429/503. Materials/quiz vẫn regen.
        core_regen = state.get("core_regen_count", 0)
        if core_regen < get_settings().max_core_regenerate:
            core, used_mock = generator.generate_core(context, state.get("sources"))
            updates["core"] = core
            updates["core_regen_count"] = core_regen + 1
            if used_mock:
                updates["used_mock"] = True
        else:
            logger.info("node=regen BỎ QUA core (đã đạt trần max_core_regenerate=%d)", core_regen)
            warnings.append("Bỏ qua regenerate core (đã đạt trần để tránh dồn call Pro).")
    if "materials" in groups:
        materials, _ = generator.generate_materials(
            context, updates.get("core") or state.get("core", {}), state.get("sources")
        )
        updates["materials"] = materials
    if "quiz" in groups:
        quiz, _ = generator.generate_quiz(context, updates.get("core") or state.get("core", {}), state.get("sources"))
        updates["quiz"] = quiz

    warnings.append(f"Đã regenerate nhóm: {', '.join(groups)} (lần {updates['regen_count']}).")
    updates["warnings"] = warnings
    return updates


# --------------------------------------------------------------------------- #
# Hàm điều kiện cho conditional edges
# --------------------------------------------------------------------------- #


def route_after_validate(state: GenState) -> str:
    """Nhánh: có source document thì retrieve, không thì sang core."""
    return "retrieve" if (state.get("documents") or []) else "core"


def safety_gate(state: GenState) -> str:
    """Nhánh an toàn: bài có thí nghiệm mà thiếu safety_notes -> quay lại core."""
    core = state.get("core", {})
    needs_exp = lesson_needs_experiment(state.get("context", {}), core)
    missing_safety = not (core.get("safety_notes") or [])
    if needs_exp and missing_safety and state.get("core_attempts", 0) < 2:
        return "core"
    return "materials"
