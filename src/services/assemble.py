"""Bước 8 (flow) — đồng bộ học liệu đã duyệt vào giáo án (mục II + mục III + phụ lục).

Rule-based, không gọi LLM: ghép tiêu đề học liệu vào mục II, dựng 'Tổ chức thực hiện'
theo 4 bước CV 5512 có dẫn chiếu học liệu, đổ nội dung phiếu/câu hỏi vào phieu_hoc_tap,
và liệt kê phụ lục. Deterministic -> dễ test, nhanh.
"""
from __future__ import annotations

from typing import Any

# Các loại học liệu mà nội dung "bản học sinh" có thể đổ thẳng vào ô phiếu học tập của HĐ.
_PHIEU_TYPES = ("phieu_hoc_tap", "cau_hoi", "so_do")
# Các khóa student_view chứa danh sách nhiệm vụ/câu hỏi (tùy loại).
_TASK_KEYS = ("tasks", "questions", "blanks")


def _build_to_chuc(titles: str) -> str:
    """Tổ chức thực hiện 4 bước CV 5512, có dẫn chiếu học liệu của hoạt động."""
    return (
        f"Bước 1: Chuyển giao nhiệm vụ — GV sử dụng {titles} để giao nhiệm vụ học tập.\n"
        "Bước 2: Thực hiện nhiệm vụ — HS thực hiện theo học liệu, GV quan sát và hỗ trợ.\n"
        "Bước 3: Báo cáo, thảo luận — HS trình bày kết quả, nhóm khác nhận xét, bổ sung.\n"
        "Bước 4: Kết luận, đánh giá — GV nhận xét, chuẩn kiến thức."
    )


def _phieu_items(material: dict[str, Any]) -> list[str]:
    sv = material.get("student_view") or {}
    for k in _TASK_KEYS:
        items = sv.get(k)
        if isinstance(items, list) and items:
            return [str(x) for x in items]
    return []


def assemble_giaoan(content: dict[str, Any]) -> dict[str, Any]:
    """Trả về ``content`` mới đã đồng bộ: cập nhật materials (mục II), procedure (mục III)
    và thêm ``appendix``. Chỉ dùng các học liệu đã được giáo viên duyệt (approved)."""
    procedure = content.get("procedure") or []
    generated = content.get("generated_materials") or []
    approved = [m for m in generated if m.get("approved")]

    by_phase: dict[str, list[dict[str, Any]]] = {}
    for m in approved:
        by_phase.setdefault(m.get("phase_id", ""), []).append(m)

    new_proc: list[dict[str, Any]] = []
    for step in procedure:
        s = dict(step)
        mats = by_phase.get(s.get("phase_id", ""), [])
        if mats:
            s["to_chuc_thuc_hien"] = _build_to_chuc(", ".join(m.get("title", "") for m in mats))
            phieu: list[str] = []
            for m in mats:
                if m.get("type") in _PHIEU_TYPES:
                    phieu += _phieu_items(m)
            if phieu:
                s["phieu_hoc_tap"] = phieu
        new_proc.append(s)

    # Mục II: giữ danh sách dự kiến + bổ sung tiêu đề học liệu đã duyệt (dedup, giữ thứ tự).
    materials = list(content.get("materials") or [])
    for m in approved:
        title = m.get("title", "")
        if title and title not in materials:
            materials.append(title)

    appendix = [
        f"Phụ lục {i}: {m.get('title', '')}" for i, m in enumerate(approved, start=1)
    ]

    out = dict(content)
    out["procedure"] = new_proc
    out["materials"] = materials
    out["appendix"] = appendix
    return out
