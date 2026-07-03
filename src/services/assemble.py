"""Bước 8 (flow) — đồng bộ học liệu đã duyệt vào giáo án theo chuẩn CV 5512.

Rule-based, không gọi LLM. Bố cục chuẩn:
- Mục II (materials): LIỆT KÊ tên học liệu kèm số phụ lục — "Phiếu học tập số 1 (Phụ lục 1)".
- Mục III (procedure): "Tổ chức thực hiện" chỉ DẪN CHIẾU học liệu "(Phụ lục N)", KHÔNG đổ nội dung.
- Phụ lục: NỘI DUNG ĐẦY ĐỦ của học liệu đặt ở cuối (do export render theo ``appendix_no``).

Mỗi học liệu đã duyệt được gán ``appendix_no`` (1..N) để II/III/phụ lục cùng trỏ một số.
Deterministic -> dễ test, nhanh.
"""
from __future__ import annotations

from typing import Any


def _build_to_chuc(refs: str) -> str:
    """Tổ chức thực hiện 4 bước CV 5512, có DẪN CHIẾU học liệu (kèm số phụ lục)."""
    return (
        f"Bước 1: Chuyển giao nhiệm vụ — GV sử dụng {refs} để giao nhiệm vụ học tập.\n"
        "Bước 2: Thực hiện nhiệm vụ — HS thực hiện theo học liệu, GV quan sát và hỗ trợ.\n"
        "Bước 3: Báo cáo, thảo luận — HS trình bày kết quả, nhóm khác nhận xét, bổ sung.\n"
        "Bước 4: Kết luận, đánh giá — GV nhận xét, chuẩn kiến thức."
    )


def assemble_giaoan(
    content: dict[str, Any], preserve_phases: set[str] | None = None
) -> dict[str, Any]:
    """Trả về ``content`` mới đã đồng bộ theo chuẩn CV 5512: cập nhật materials (mục II),
    procedure (mục III — dẫn chiếu) và đánh số phụ lục cho học liệu đã duyệt (``appendix_no``).
    Chỉ dùng học liệu giáo viên đã duyệt (``approved``); nội dung đầy đủ để export render ở phụ lục.

    ``preserve_phases``: phase_id GIỮ NGUYÊN d) hiện tại (GV đã sửa tay + học liệu của hoạt
    động đó không đổi từ lần đồng bộ trước) — không đè văn bản mẫu lên."""
    preserve_phases = preserve_phases or set()
    procedure = content.get("procedure") or []
    generated = content.get("generated_materials") or []
    approved = [m for m in generated if m.get("approved")]

    # Đánh số phụ lục 1..N cho học liệu đã duyệt (II/III/phụ lục cùng trỏ một số).
    for i, m in enumerate(approved, start=1):
        m["appendix_no"] = i

    by_phase: dict[str, list[dict[str, Any]]] = {}
    for m in approved:
        by_phase.setdefault(m.get("phase_id", ""), []).append(m)

    def _ref(m: dict[str, Any]) -> str:
        return f"{m.get('title', '')} (Phụ lục {m.get('appendix_no', '')})"

    new_proc: list[dict[str, Any]] = []
    for step in procedure:
        s = dict(step)
        mats = by_phase.get(s.get("phase_id", ""), [])
        if mats and str(s.get("phase_id", "")) not in preserve_phases:
            # Chỉ DẪN CHIẾU (Phụ lục N) — nội dung phiếu/học liệu nằm ở phụ lục, không đổ vào III.
            s["to_chuc_thuc_hien"] = _build_to_chuc(", ".join(_ref(m) for m in mats))
        new_proc.append(s)

    # Mục II: giữ danh sách dự kiến + bổ sung tên học liệu đã duyệt kèm số phụ lục (dedup).
    materials = list(content.get("materials") or [])
    for m in approved:
        entry = _ref(m)
        if entry not in materials:
            materials.append(entry)

    appendix = [f"Phụ lục {m.get('appendix_no')}: {m.get('title', '')}" for m in approved]

    out = dict(content)
    out["procedure"] = new_proc
    out["materials"] = materials
    out["appendix"] = appendix
    out["generated_materials"] = generated  # đã gắn appendix_no cho các học liệu đã duyệt
    return out
