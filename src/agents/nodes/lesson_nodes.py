"""Các node của generator graph (mục 10 / sơ đồ Agent Flow chapter-03)."""
from __future__ import annotations

import logging
from typing import Any

from src.agents.state import GenState
from src.config import get_settings
from src.services import generator, retrieval
from src.services.checklist import (
    fixable_groups,
    lesson_needs_experiment,
    run_checklist,
)

logger = logging.getLogger(__name__)


def _warn(state: GenState, msg: str) -> list[str]:
    warnings = list(state.get("warnings", []))
    if msg not in warnings:
        warnings.append(msg)
    return warnings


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
        sources = retrieval.retrieve_documents(
            documents, state.get("context", {}), top_k=get_settings().rag_top_k
        )
    except Exception as exc:  # noqa: BLE001 - RAG hỏng không nên làm gãy generate
        logger.warning("RAG retrieve lỗi, sinh không kèm nguồn: %s", exc)
        sources = []
    return {"sources": sources}


def gen_core_node(state: GenState) -> dict[str, Any]:
    core, used_mock = generator.generate_core(state.get("context", {}), state.get("sources"))
    updates: dict[str, Any] = {
        "core": core,
        "core_attempts": state.get("core_attempts", 0) + 1,
    }
    if used_mock:
        updates["used_mock"] = True
        updates["warnings"] = _warn(state, "Nhóm 'lesson core' dùng mock fallback.")
    return updates


def gen_materials_node(state: GenState) -> dict[str, Any]:
    materials, used_mock = generator.generate_materials(
        state.get("context", {}), state.get("core", {}), state.get("sources")
    )
    updates: dict[str, Any] = {"materials": materials}
    if used_mock:
        updates["used_mock"] = True
        updates["warnings"] = _warn(state, "Nhóm 'học liệu' dùng mock fallback.")
    return updates


def gen_quiz_node(state: GenState) -> dict[str, Any]:
    quiz, used_mock = generator.generate_quiz(
        state.get("context", {}), state.get("core", {}), state.get("sources")
    )
    updates: dict[str, Any] = {"quiz": quiz}
    if used_mock:
        updates["used_mock"] = True
        updates["warnings"] = _warn(state, "Nhóm 'quiz + answer key' dùng mock fallback.")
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
    checklist = run_checklist(state.get("draft", {}), state.get("context", {}))
    return {"checklist": checklist}


def regen_node(state: GenState) -> dict[str, Any]:
    """Regenerate đúng nhóm module còn fail sửa được (core/materials/quiz)."""
    groups = fixable_groups(state.get("checklist", []))
    context = state.get("context", {})
    updates: dict[str, Any] = {"regen_count": state.get("regen_count", 0) + 1}
    warnings = list(state.get("warnings", []))

    if "core" in groups:
        core, used_mock = generator.generate_core(context, state.get("sources"))
        updates["core"] = core
        if used_mock:
            updates["used_mock"] = True
    if "materials" in groups:
        materials, _ = generator.generate_materials(
            context, updates.get("core") or state.get("core", {}), state.get("sources")
        )
        updates["materials"] = materials
    if "quiz" in groups:
        quiz, _ = generator.generate_quiz(
            context, updates.get("core") or state.get("core", {}), state.get("sources")
        )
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
