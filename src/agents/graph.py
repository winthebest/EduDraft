"""Generator graph trên LangGraph (ADR-002).

Nhánh + loop để LangGraph thực sự cần thiết (theo chapter-03):
- Nhánh có điều kiện ở retrieval (chỉ chạy khi có source document).
- Nhánh an toàn: thiếu safety_notes ở bài thí nghiệm -> quay lại core.
- Vòng lặp checklist: còn fail sửa được và chưa hết lượt -> regenerate nhóm thiếu.
"""
from __future__ import annotations

import logging
from collections.abc import Iterator
from typing import Any

from langgraph.graph import END, StateGraph

from src.agents.nodes.lesson_nodes import (
    checklist_node,
    gen_core_node,
    gen_extras_node,
    merge_node,
    regen_node,
    retrieve_node,
    route_after_validate,
    safety_gate,
    validate_node,
)
from src.agents.state import GenState
from src.config import get_settings
from src.services.checklist import has_fixable_fail

logger = logging.getLogger(__name__)


def decision_after_checklist(state: GenState) -> str:
    """Còn fail sửa được và chưa vượt ngưỡng regenerate -> regen, ngược lại kết thúc."""
    max_regen = get_settings().max_regenerate
    if has_fixable_fail(state.get("checklist", [])) and state.get("regen_count", 0) < max_regen:
        return "regen"
    return END


def build_generator_graph():
    graph = StateGraph(GenState)

    graph.add_node("validate", validate_node)
    graph.add_node("retrieve", retrieve_node)
    graph.add_node("core", gen_core_node)
    # extras = học liệu (Call 2) + quiz (Call 3) chạy SONG SONG trong 1 node
    graph.add_node("extras", gen_extras_node)
    graph.add_node("merge", merge_node)
    graph.add_node("checklist", checklist_node)
    graph.add_node("regen", regen_node)

    graph.set_entry_point("validate")
    # Nhánh retrieval có điều kiện
    graph.add_conditional_edges(
        "validate", route_after_validate, {"retrieve": "retrieve", "core": "core"}
    )
    graph.add_edge("retrieve", "core")
    # Nhánh an toàn (loop về core nếu thiếu safety); qua được thì sang extras
    graph.add_conditional_edges(
        "core", safety_gate, {"core": "core", "materials": "extras"}
    )
    graph.add_edge("extras", "merge")
    graph.add_edge("merge", "checklist")
    # Vòng lặp checklist -> regenerate -> merge lại
    graph.add_conditional_edges(
        "checklist", decision_after_checklist, {"regen": "regen", END: END}
    )
    graph.add_edge("regen", "merge")

    return graph.compile()


generator_graph = build_generator_graph()


def run_generator(
    context: dict[str, Any], documents: list[dict] | None = None
) -> dict[str, Any]:
    """Chạy graph 1 lần, trả về kết quả đã chuẩn hóa cho route /generate."""
    initial: GenState = {
        "context": context,
        "documents": documents or [],
        "regen_count": 0,
        "core_attempts": 0,
        "warnings": [],
        "used_mock": False,
    }
    final = generator_graph.invoke(initial)
    return _result_from_state(final)


def _result_from_state(state: dict[str, Any]) -> dict[str, Any]:
    """Chuẩn hóa state graph -> payload cho route /generate.

    Nếu chưa kịp ``merge`` (lỗi giữa chừng) mà đã có nhóm nào đó -> tự ghép draft một
    phần (như merge_node) để KHÔNG mất trắng cả mẻ — phục vụ lưu-một-phần ở streaming.
    """
    draft = state.get("draft")
    if not draft:
        draft = {}
        draft.update(state.get("core") or {})
        draft.update(state.get("materials") or {})
        draft.update(state.get("quiz") or {})
    return {
        "draft": draft,
        "checklist": state.get("checklist", []),
        "source_chunks": state.get("sources", []),
        "warnings": state.get("warnings", []),
        "used_mock": state.get("used_mock", False),
    }


# (key state xuất hiện lần đầu) -> (tên stage gửi cho FE). materials/quiz cùng map "extras"
# nên chỉ phát 1 lần (dedup theo tên stage). Thứ tự khớp pipeline: retrieve->core->extras->checklist.
_STAGE_SEQUENCE: tuple[tuple[str, str], ...] = (
    ("sources", "retrieve"),
    ("core", "core"),
    ("materials", "extras"),
    ("quiz", "extras"),
    ("checklist", "checklist"),
)


def stream_generator(
    context: dict[str, Any], documents: list[dict] | None = None
) -> Iterator[dict[str, Any]]:
    """Chạy graph theo từng super-step, phát sự kiện tiến trình THẬT (không đoán theo giờ).

    Yield lần lượt:
    - ``{"type": "stage", "stage": <retrieve|core|extras|checklist|regen>, ...}`` mỗi khi
      một mốc pipeline hoàn tất (suy ra từ key state xuất hiện lần đầu -> không phụ thuộc tên
      node, đổi graph vẫn chạy).
    - cuối cùng ``{"type": "result", "ok": bool, ...}`` (payload như run_generator) HOẶC
      ``{"type": "error", "detail": ...}`` nếu hỏng mà chưa có gì để giữ.

    Lỗi giữa chừng (graph fail-soft nên hiếm) -> giữ phần đã sinh (``ok=False``) thay vì mất mẻ.
    """
    initial: GenState = {
        "context": context,
        "documents": documents or [],
        "regen_count": 0,
        "core_attempts": 0,
        "warnings": [],
        "used_mock": False,
    }
    seen: set[str] = set()
    last: dict[str, Any] = dict(initial)
    emitted_regen = 0
    try:
        for state in generator_graph.stream(initial, stream_mode="values"):
            last = state
            for key, stage in _STAGE_SEQUENCE:
                if stage not in seen and state.get(key) is not None:
                    seen.add(stage)
                    yield {"type": "stage", "stage": stage}
            regen = state.get("regen_count", 0)
            if regen > emitted_regen:
                emitted_regen = regen
                yield {"type": "stage", "stage": "regen", "regen": regen}
    except Exception as exc:  # noqa: BLE001 - giữ phần đã sinh thay vì mất trắng
        logger.warning("stream_generator lỗi giữa chừng: %s", exc, exc_info=True)
        result = _result_from_state(last)
        if result["draft"]:
            result["warnings"] = [
                *result["warnings"],
                "Sinh chưa trọn vẹn (lỗi giữa chừng) — đã giữ phần đã hoàn thành, bạn có thể Sinh lại.",
            ]
            yield {"type": "result", "ok": False, **result}
        else:
            yield {"type": "error", "detail": "Sinh giáo án thất bại tạm thời, vui lòng thử lại."}
        return
    yield {"type": "result", "ok": True, **_result_from_state(last)}
