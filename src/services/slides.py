"""Tool: Tạo SLIDE bài giảng từ giáo án (sinh 'slide plan' bằng LLM + input dán-được).

Biến đổi SƯ PHẠM giáo án -> kịch bản slide (KHÔNG copy chữ giáo án vào slide):
1 ý/slide, bullet ngắn, nội dung chi tiết để ở ghi chú người trình bày (notes).
Từ slide plan, sinh INPUT dán-được (Markdown outline / prompt) cho các AI tạo slide ngoài
(Gamma, MagicSlides, Plus AI, SlidesAI) — không tự render .pptx nữa.

Slide plan schema: ``{"slides": [{type, title, bullets[], equation, visual_hint, notes}]}``
- type: title | objectives | content | activity | safety | quiz | closing
"""

from __future__ import annotations

import json
import logging
from typing import Any

from src.config import get_settings
from src.services.llm import LLMError, call_json, llm_available
from src.services.rich_text import plain

logger = logging.getLogger(__name__)

_SYSTEM = (
    "Bạn là chuyên gia thiết kế SLIDE bài giảng cho giáo viên Hóa học THPT lớp 10 Việt Nam. "
    "Nhiệm vụ: biến giáo án thành kịch bản slide để TRÌNH CHIẾU trên lớp. "
    "Luôn trả về DUY NHẤT một object JSON hợp lệ, không kèm giải thích ngoài JSON. "
    "NGUYÊN TẮC SƯ PHẠM (bắt buộc): mỗi slide CHỈ 1 ý chính; tiêu đề ngắn; tối đa 6 bullet, "
    "mỗi bullet ≤ 12 từ, TUYỆT ĐỐI không viết đoạn văn dài lên slide; nội dung chi tiết và "
    "lời giảng đưa vào 'notes' (ghi chú người trình bày). Công thức/phương trình hóa học dùng "
    "chỉ số dưới Unicode (H₂SO₄, Fe₃O₄) và mũi tên →. Đây là slide để dạy, không phải chép giáo án."
)


def _draft_block(context: dict[str, Any], draft: dict[str, Any]) -> str:
    """Khối dữ liệu giáo án đưa vào prompt (chỉ phần cần cho slide)."""
    procedure = [
        {k: s.get(k) for k in ("phase", "muc_tieu", "noi_dung", "san_pham")} for s in (draft.get("procedure") or [])
    ]
    payload = {
        "ten_bai": context.get("lesson_name") or context.get("title", ""),
        "khoi_lop": context.get("grade_level", ""),
        "bo_sach": context.get("textbook_series", ""),
        "objectives": draft.get("objectives"),
        "key_concepts": draft.get("key_concepts"),
        "chemical_equations": draft.get("chemical_equations"),
        "procedure": procedure,
        "safety_notes": draft.get("safety_notes"),
        "quiz": draft.get("quiz"),
        "homework": draft.get("homework"),
    }
    return "GIÁO ÁN (nguồn để dựng slide):\n" + json.dumps(payload, ensure_ascii=False)


def _task() -> str:
    return (
        "\n\nDựng deck slide ĐẦY ĐỦ bám tiến trình dạy: 1 slide tiêu đề -> 1 slide mục tiêu -> "
        "các slide theo từng hoạt động (procedure) -> slide an toàn (CHỈ khi có thí nghiệm/hóa "
        "chất) -> slide củng cố (từ quiz) -> slide dặn dò (homework). "
        "Trả JSON đúng khóa:\n"
        '{"slides": [{"type": str, "title": str, "bullets": [str], "equation": str, '
        '"visual_hint": str, "notes": str}]}\n'
        "type ∈ [title, objectives, content, activity, safety, quiz, closing]. "
        'equation để "" nếu slide không có phương trình. visual_hint là gợi ý hình minh họa '
        'trong ngoặc vuông (vd "[Chèn hình thí nghiệm Fe + HCl]"), để "" nếu không cần.'
    )


def generate_slide_plan(context: dict[str, Any], draft: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """Sinh slide plan từ giáo án. Trả ``(plan, used_mock)``. Lỗi/không key -> mock tất định."""
    if not llm_available():
        logger.info("slides: chưa có API key thật -> dùng slide plan mẫu (tất định)")
        return mock_slide_plan(context, draft), True
    prompt = _draft_block(context, draft) + _task()
    try:
        plan = call_json(_SYSTEM, prompt, model=get_settings().resolved_materials_model)
        slides = plan.get("slides") if isinstance(plan, dict) else None
        if not slides:
            raise LLMError("slide plan rỗng")
        return {"slides": slides}, False
    except LLMError as exc:
        logger.warning("slides: LLM lỗi -> dùng slide plan mẫu tất định: %s", exc)
        return mock_slide_plan(context, draft), True


# Các app AI tạo slide gợi ý cho người dùng (mở nhanh + dán input vào).
# ``input``: loại input bấm-là-chép cho luồng 1-chạm — "markdown" (Dán/Import outline) hoặc
# "prompt" (mô tả/Generate). Quyết định theo chế độ chính của từng app.
SLIDE_APPS: list[dict[str, str]] = [
    {"name": "Gamma", "url": "https://gamma.app/create", "mode": "Dán văn bản / Import", "input": "markdown"},
    {"name": "MagicSlides", "url": "https://www.magicslides.app/", "mode": "Text / Topic", "input": "markdown"},
    {"name": "Plus AI", "url": "https://plusai.com/", "mode": "Outline (Google Slides/PPT)", "input": "markdown"},
    {"name": "SlidesAI", "url": "https://www.slidesai.io/", "mode": "Text (Google Slides)", "input": "prompt"},
]


def to_markdown(context: dict[str, Any], plan: dict[str, Any]) -> str:
    """slide_plan -> Markdown outline DÁN ĐƯỢC vào Gamma/MagicSlides/Plus AI (1 heading = 1 slide).

    Theo pattern chung của các AI tạo slide: H1 = tiêu đề bài, mỗi H2 = 1 slide, bullet `-`,
    ghi chú GV để ở blockquote `>` (các app coi là speaker notes/nội dung phụ).
    """
    name = context.get("lesson_name") or context.get("title", "Bài học")
    sub = f"Hóa học {context.get('grade_level', '')} · {context.get('textbook_series', '')}".strip(" ·")
    lines: list[str] = [f"# {name}"]
    if sub:
        lines.append(f"_{sub}_")
    lines.append("")
    for s in plan.get("slides", []):
        if s.get("type") == "title":
            continue  # đã là H1 ở trên
        lines.append(f"## {s.get('title', '')}")
        for b in s.get("bullets") or []:
            lines.append(f"- {b}")
        if s.get("equation"):
            lines.append(f"- **Phương trình:** {s['equation']}")
        if s.get("visual_hint"):
            lines.append(f"- _{s['visual_hint']}_")
        if s.get("notes"):
            lines.append(f"> Ghi chú GV: {s['notes']}")
        lines.append("")
    return "\n".join(lines).strip()


def to_prompt(context: dict[str, Any], plan: dict[str, Any]) -> str:
    """slide_plan -> 1 PROMPT (generate-mode) cho app chỉ nhận mô tả + cài đặt."""
    name = context.get("lesson_name") or context.get("title", "bài học")
    grade = context.get("grade_level", "")
    series = context.get("textbook_series", "")
    n = len(plan.get("slides", []))
    phases = [s.get("title", "") for s in plan.get("slides", []) if s.get("type") in ("content", "activity")]
    flow = " → ".join(p for p in phases if p) or "các hoạt động chính"
    return (
        f'Tạo bài giảng trình chiếu cho tiết Hóa học lớp {grade}: "{name}" '
        f"(bộ sách {series}). Đối tượng: học sinh lớp 10 Việt Nam. "
        f"Khoảng {n} slide, ngôn ngữ tiếng Việt. "
        f"Cấu trúc: Mục tiêu → {flow} → Củng cố → Dặn dò. "
        "Yêu cầu: mỗi slide 1 ý chính, bullet ngắn gọn (không nhồi chữ), giữ công thức hóa học "
        "đúng (chỉ số dưới Unicode H₂SO₄, mũi tên →), phong cách sư phạm sinh động cho HS lớp 10."
    )


def _bullets_from_text(text: str, limit: int = 4) -> list[str]:
    """Cắt một đoạn nội dung thành vài bullet ngắn (fallback tất định, không LLM)."""
    if not text:
        return []
    parts = [p.strip() for p in str(text).replace("\n", ". ").split(". ") if p.strip()]
    return parts[:limit]


def mock_slide_plan(context: dict[str, Any], draft: dict[str, Any]) -> dict[str, Any]:
    """Dựng slide plan TẤT ĐỊNH thẳng từ giáo án (không LLM) — dùng khi không key/LLM lỗi."""
    name = context.get("lesson_name") or context.get("title", "Bài học")
    slides: list[dict[str, Any]] = [
        {
            "type": "title",
            "title": str(name),
            "bullets": [],
            "equation": "",
            "visual_hint": "",
            "notes": "",
            "subtitle": f"Hóa học {context.get('grade_level', '')} · {context.get('textbook_series', '')}".strip(" ·"),
        }
    ]

    objs = draft.get("objectives") or {}
    obj_bullets: list[str] = []
    # Mục tiêu có thể là rich text -> strip HTML để text slide không dính thẻ.
    if isinstance(objs, dict):
        for key in ("kien_thuc", "nang_luc", "pham_chat"):
            obj_bullets += [plain(x) for x in (objs.get(key) or [])]
    elif isinstance(objs, list):
        obj_bullets = [plain(x) for x in objs]
    if obj_bullets:
        slides.append(
            {
                "type": "objectives",
                "title": "Mục tiêu bài học",
                "bullets": obj_bullets[:6],
                "equation": "",
                "visual_hint": "",
                "notes": "",
            }
        )

    equations = draft.get("chemical_equations") or []
    for i, step in enumerate(draft.get("procedure") or []):
        slides.append(
            {
                "type": "content",
                "title": step.get("phase") or f"Hoạt động {i + 1}",
                "bullets": _bullets_from_text(step.get("noi_dung", "")),
                "equation": equations[i] if i < len(equations) else "",
                "visual_hint": "",
                "notes": str(step.get("san_pham") or ""),
            }
        )

    if draft.get("safety_notes"):
        slides.append(
            {
                "type": "safety",
                "title": "⚠ An toàn thí nghiệm",
                "bullets": list(draft.get("safety_notes") or [])[:6],
                "equation": "",
                "visual_hint": "",
                "notes": "",
            }
        )

    quiz = draft.get("quiz") or []
    if quiz:
        slides.append(
            {
                "type": "quiz",
                "title": "Củng cố",
                "bullets": [str(q.get("question", "")) for q in quiz[:5]],
                "equation": "",
                "visual_hint": "",
                "notes": "",
            }
        )

    if draft.get("homework"):
        slides.append(
            {
                "type": "closing",
                "title": "Dặn dò",
                "bullets": _bullets_from_text(draft.get("homework", "")),
                "equation": "",
                "visual_hint": "",
                "notes": "",
            }
        )

    return {"slides": slides}
