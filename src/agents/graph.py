"""Generator graph trên LangGraph (ADR-002).

Nhánh + loop để LangGraph thực sự cần thiết (theo chapter-03):
- Nhánh có điều kiện ở retrieval (chỉ chạy khi có source document).
- Nhánh an toàn: thiếu safety_notes ở bài thí nghiệm -> quay lại core.
- Vòng lặp checklist: còn fail sửa được và chưa hết lượt -> regenerate nhóm thiếu.
"""

from __future__ import annotations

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


def decision_after_checklist(state: GenState) -> str:
    """Còn fail sửa được và chưa vượt ngưỡng regenerate -> regen, ngược lại kết thúc."""
    max_regen = get_settings().max_regenerate
    if has_fixable_fail(state.get("checklist", [])) and state.get("regen_count", 0) < max_regen:
        return "regen"
    return END


def build_generator_graph() -> Any:
    """Dựng + compile graph sinh giáo án: validate→retrieve→core→extras→merge→checklist(→regen)."""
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
    graph.add_conditional_edges("validate", route_after_validate, {"retrieve": "retrieve", "core": "core"})
    graph.add_edge("retrieve", "core")
    # Nhánh an toàn (loop về core nếu thiếu safety); qua được thì sang extras
    graph.add_conditional_edges("core", safety_gate, {"core": "core", "materials": "extras"})
    graph.add_edge("extras", "merge")
    graph.add_edge("merge", "checklist")
    # Vòng lặp checklist -> regenerate -> merge lại
    graph.add_conditional_edges("checklist", decision_after_checklist, {"regen": "regen", END: END})
    graph.add_edge("regen", "merge")

    return graph.compile()


generator_graph = build_generator_graph()


def run_generator(context: dict[str, Any], documents: list[dict] | None = None) -> dict[str, Any]:
    """Chạy graph 1 lần, trả về kết quả đã chuẩn hóa cho legacy/internal callers."""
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
    """Chuẩn hóa state graph -> payload cho legacy/internal callers.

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
