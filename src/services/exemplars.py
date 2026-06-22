"""Thư viện few-shot exemplar cho generate_core (Call 1).

Đọc ``resources/exemplars/*.json`` (mỗi file 1 giáo án mẫu đã chuẩn hóa shape
``LessonDraft`` trong khóa ``draft``), rồi CHỌN ĐỘNG 1 mẫu cho bài đang sinh:

- Ưu tiên mẫu **cùng ``lesson_type``**.
- **LOẠI mẫu trùng tên bài đang sinh** để AI không copy nguyên (chống rò rỉ few-shot).
- Không có mẫu hợp lệ -> trả ``None`` (generate_core fallback exemplar tĩnh trong template).
"""
from __future__ import annotations

import functools
import json
from pathlib import Path
from typing import Any

_EXEMPLARS_DIR = Path(__file__).resolve().parents[2] / "resources" / "exemplars"


@functools.lru_cache(maxsize=1)
def _load_all() -> tuple[dict[str, Any], ...]:
    """Đọc 1 lần toàn bộ exemplar JSON hợp lệ (có khóa ``draft``)."""
    out: list[dict[str, Any]] = []
    if not _EXEMPLARS_DIR.is_dir():
        return ()
    for path in sorted(_EXEMPLARS_DIR.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(data, dict) and data.get("draft"):
            out.append(data)
    return tuple(out)


def _norm(value: Any) -> str:
    return " ".join(str(value or "").lower().split())


def select_exemplar(context: dict[str, Any]) -> dict[str, Any] | None:
    """Chọn phần ``draft`` của 1 exemplar phù hợp nhất cho bài đang sinh.

    Ưu tiên cùng ``lesson_type``; loại mẫu trùng tên bài (rò rỉ). Hết ứng viên -> None.
    """
    exemplars = _load_all()
    if not exemplars:
        return None

    lesson_type = _norm(context.get("lesson_type"))
    cur_title = _norm(context.get("lesson_name") or context.get("title"))

    # Chống rò rỉ: bỏ mẫu trùng đúng bài đang sinh.
    candidates = [
        e for e in exemplars if not (cur_title and _norm(e.get("title")) == cur_title)
    ]
    if not candidates:
        return None  # chỉ còn đúng bài đó -> không dùng, để fallback exemplar tĩnh

    same_type = [
        e for e in candidates if lesson_type and _norm(e.get("lesson_type")) == lesson_type
    ]
    pool = same_type or candidates
    return pool[0].get("draft")
