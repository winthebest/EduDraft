from __future__ import annotations

from typing import Any, TypedDict


class GenState(TypedDict, total=False):
    """State cho generator graph (mục 10 / ADR-002).

    total=False: mọi field optional, mỗi node đọc/ghi phần của mình.
    """

    # Input
    context: dict[str, Any]      # lesson context đã normalize
    documents: list[dict]        # tài liệu nguồn thô (để chunk)

    # Trung gian
    sources: list[dict]          # chunk top-k đã truy xuất
    core: dict[str, Any]         # output Call 1
    materials: dict[str, Any]    # output Call 2
    quiz: dict[str, Any]         # output Call 3
    draft: dict[str, Any]        # merge của core+materials+quiz
    checklist: list[dict]        # kết quả checklist rule-based

    # Điều khiển vòng lặp / nhánh
    core_attempts: int           # số lần chạy core (chặn loop safety-gate)
    regen_count: int             # số lần regenerate theo checklist (cap = max_regenerate)
    core_regen_count: int        # số lần regenerate riêng CORE (cap = max_core_regenerate)

    # Quan sát
    used_mock: bool              # có ít nhất 1 nhóm dùng mock fallback
    warnings: list[str]
