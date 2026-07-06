"""FR-16 — Thư viện template giáo án (khung CV 5512).

Đọc các file JSON khung trong ``resources/templates/`` và trả về dưới dạng
``LessonTemplate``. FR-03 sẽ dùng ``get_template()`` để lấy khung + exemplar
khi sinh giáo án.
"""

from __future__ import annotations

import functools
import json
from pathlib import Path

from src.models.schemas import LessonTemplate

_TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "resources" / "templates"
_DEFAULT_ID = "cv5512"


@functools.lru_cache(maxsize=1)
def _load_all() -> dict[str, LessonTemplate]:
    """Đọc 1 lần toàn bộ template JSON (cache cho các lần gọi sau)."""
    out: dict[str, LessonTemplate] = {}
    if not _TEMPLATES_DIR.is_dir():
        return out
    for path in sorted(_TEMPLATES_DIR.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        template = LessonTemplate(**data)
        out[template.id] = template
    return out


def list_templates() -> list[LessonTemplate]:
    """Trả danh sách template có sẵn (mặc định CV 5512 đứng đầu)."""
    templates = list(_load_all().values())
    templates.sort(key=lambda t: (t.id != _DEFAULT_ID, t.name))
    return templates


def get_template(template_id: str | None) -> LessonTemplate | None:
    """Lấy khung theo id; fallback về CV 5512 để FR-03 không bao giờ vỡ."""
    templates = _load_all()
    if template_id and template_id in templates:
        return templates[template_id]
    return templates.get(_DEFAULT_ID)
