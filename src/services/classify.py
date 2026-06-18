"""FR-18 — Tự nhận diện loại bài (lý thuyết vs có thí nghiệm/thực hành).

Đọc thông tin bài + nội dung SGK đã trích (FR-02) -> 1 call LLM (temp ≈ 0) phân
loại. Không có key / lỗi -> fallback heuristic theo từ khóa. Kết quả là ĐỀ XUẤT,
giáo viên xác nhận/sửa trước khi generate (giá trị chốt liên kết safety gate FR-13).

Giá trị lesson_type khớp với UI + safety gate hiện có:
- ``ly_thuyet``  — bài lý thuyết.
- ``thuc_hanh``  — bài có thí nghiệm/thực hành (kích hoạt yêu cầu an toàn).
"""
from __future__ import annotations

from typing import Any

from src.config import get_settings
from src.services.llm import LLMError, call_json

THEORY = "ly_thuyet"
EXPERIMENT = "thuc_hanh"

# Từ khóa gợi ý bài có thí nghiệm/thực hành (khớp _EXP_KEYWORDS của checklist).
_EXP_KEYWORDS = (
    "thí nghiệm",
    "thực hành",
    "phản ứng",
    "hóa chất",
    "quan sát",
    "điều chế",
    "chưng cất",
    "đốt cháy",
    "dung dịch",
    "thuc_hanh",
)

_SYSTEM = (
    "Bạn là trợ lý phân loại giáo án Hóa học THCS. Chỉ trả về DUY NHẤT một object "
    "JSON hợp lệ, không kèm giải thích ngoài JSON."
)

_MAX_SOURCE_CHARS = 4000


def _source_text(sources: list[dict[str, Any]] | None) -> str:
    if not sources:
        return ""
    joined = "\n".join(s.get("content") or s.get("text") or "" for s in sources)
    return joined[:_MAX_SOURCE_CHARS]


def _heuristic(context: dict[str, Any], sources: list[dict[str, Any]] | None) -> dict[str, Any]:
    """Fallback rule-based khi không gọi được LLM."""
    blob = " ".join(
        [
            context.get("lesson_name", "") or context.get("title", ""),
            context.get("unit_topic", ""),
            " ".join(context.get("key_concepts", []) or []),
            " ".join(context.get("objectives", []) or []),
            _source_text(sources),
        ]
    ).lower()
    hits = [k for k in _EXP_KEYWORDS if k in blob]
    if hits:
        return {
            "lesson_type": EXPERIMENT,
            "confidence": 0.65,
            "reason": f"Phát hiện từ khóa gợi ý thí nghiệm/thực hành: {', '.join(hits[:4])}.",
        }
    return {
        "lesson_type": THEORY,
        "confidence": 0.6,
        "reason": "Không thấy dấu hiệu thí nghiệm/hóa chất trong thông tin bài.",
    }


def _normalize(raw: dict[str, Any], fallback: dict[str, Any]) -> dict[str, Any]:
    """Chuẩn hóa output LLM về đúng 2 giá trị + confidence [0,1]."""
    lt = str(raw.get("lesson_type", "")).strip().lower()
    if lt not in (THEORY, EXPERIMENT):
        # LLM có thể trả "thi_nghiem", "thực hành"... -> map về EXPERIMENT nếu liên quan.
        lt = EXPERIMENT if any(k in lt for k in ("nghiem", "hanh", "thực", "thi_")) else THEORY
    try:
        conf = float(raw.get("confidence", fallback["confidence"]))
    except (TypeError, ValueError):
        conf = fallback["confidence"]
    conf = max(0.0, min(1.0, conf))
    reason = str(raw.get("reason") or fallback["reason"]).strip()
    return {"lesson_type": lt, "confidence": round(conf, 2), "reason": reason}


def classify_lesson_type(
    context: dict[str, Any], sources: list[dict[str, Any]] | None = None
) -> tuple[dict[str, Any], bool]:
    """Phân loại loại bài. Trả ``(result, used_mock)``.

    ``result`` = {"lesson_type", "confidence", "reason"}.
    """
    fallback = _heuristic(context, sources)
    prompt = (
        "Phân loại loại bài giáo án Hóa học THCS dưới đây thành đúng MỘT trong hai:\n"
        f'- "{THEORY}": bài chủ yếu lý thuyết, không yêu cầu HS làm thí nghiệm.\n'
        f'- "{EXPERIMENT}": bài có thí nghiệm/thực hành, dùng hóa chất, cần lưu ý an toàn.\n\n'
        f"Tên bài: {context.get('lesson_name') or context.get('title', '')}\n"
        f"Chủ đề: {context.get('unit_topic', '')}\n"
        f"Mục tiêu: {context.get('objectives', [])}\n"
        f"Kiến thức trọng tâm: {context.get('key_concepts', [])}\n"
        f"Nội dung SGK (trích):\n{_source_text(sources) or '(không có)'}\n\n"
        'Trả JSON: {"lesson_type": "ly_thuyet"|"thuc_hanh", '
        '"confidence": số thực 0..1, "reason": "lý do ngắn gọn tiếng Việt"}'
    )
    try:
        raw = call_json(
            _SYSTEM, prompt, temperature=0.0,
            model=get_settings().resolved_classify_model,
        )
        return _normalize(raw, fallback), False
    except LLMError:
        return fallback, True
