"""Generator 3 nhóm call (mục 10). Mỗi nhóm tự fallback mock khi LLM lỗi.

- Call 1 (core): overview, objectives, key_concepts, chemical_equations,
  procedure, materials, safety_notes, differentiation.
- Call 2 (học liệu): worksheet, slide_outline, homework.
- Call 3 (quiz): quiz, answer_key.

Call 2/3 nhận output Call 1 làm context để bám sát procedure.
"""
from __future__ import annotations

import json
from typing import Any

from src.config import get_settings
from src.models.schemas import LessonTemplate
from src.services import mock_data
from src.services.llm import LLMError, call_json
from src.services.templates import get_template

_SYSTEM = (
    "Bạn là trợ lý soạn giáo án cho giáo viên Hóa học THCS (lớp 8-9) tại Việt Nam. "
    "Luôn trả về DUY NHẤT một object JSON hợp lệ, không kèm giải thích ngoài JSON. "
    "Viết tiếng Việt. Công thức và phương trình hóa học PHẢI dùng chỉ số dưới Unicode "
    "(ví dụ H₂SO₄, Fe₃O₄, CuSO₄), mũi tên phản ứng dùng ký tự →. "
    "Đây là bản nháp để giáo viên kiểm tra chuyên môn và an toàn trước khi dùng."
)


_TEXTBOOK_NAMES = {
    "KNTT": "Kết nối tri thức với cuộc sống",
    "CTST": "Chân trời sáng tạo",
    "CanhDieu": "Cánh diều",
}


def _context_block(context: dict[str, Any], sources: list[dict[str, Any]] | None) -> str:
    series = context.get("textbook_series", "")
    ctx_lines = [
        f"- Tên bài: {context.get('lesson_name') or context.get('title', '')}",
        f"- Bộ sách: {_TEXTBOOK_NAMES.get(series, series)}",
        f"- Số tiết: {context.get('num_periods', 1)}",
        f"- Khối lớp: {context.get('grade_level', '')}",
        f"- Thời lượng (phút): {context.get('duration_minutes', 45)}",
        f"- Chủ đề/Unit: {context.get('unit_topic', '')}",
        f"- Loại bài: {context.get('lesson_type', '')}",
        f"- Trình độ HS: {context.get('student_level', '')}",
        f"- Mục tiêu: {context.get('objectives', [])}",
        f"- Kiến thức trọng tâm: {context.get('key_concepts', [])}",
        f"- Bối cảnh lớp: {context.get('classroom_context', {})}",
        f"- Dụng cụ/hóa chất có sẵn: {context.get('available_materials', [])}",
        f"- Ràng buộc an toàn: {context.get('safety_constraints', '')}",
    ]
    block = "THÔNG TIN BÀI HỌC:\n" + "\n".join(ctx_lines)
    if sources:
        src = "\n\n".join(
            f"[{i + 1}] ({s.get('filename', '')} — {s.get('heading', '')})\n{s.get('text', '')}"
            for i, s in enumerate(sources)
        )
        block += "\n\nTÀI LIỆU NGUỒN (ưu tiên bám sát, không bịa thông tin trái nguồn):\n" + src
    return block


def _template_block(template: LessonTemplate) -> str:
    """Khối 'KHUNG GIÁO ÁN BẮT BUỘC' + exemplar (few-shot) cho prompt (FR-03)."""
    schema = template.section_schema or {}
    activities = (schema.get("tien_trinh") or {}).get("activities") or []
    act_lines = "\n".join(
        f"  {i + 1}. {a.get('label', a.get('key', ''))}" for i, a in enumerate(activities)
    )
    block = (
        f"\n\nKHUNG GIÁO ÁN BẮT BUỘC — {template.name}:\n"
        "- Mục tiêu PHẢI tách 3 phần: kiến thức, năng lực, phẩm chất.\n"
        "- Tiến trình PHẢI gồm đúng các hoạt động sau (mỗi hoạt động có đủ "
        "Mục tiêu / Nội dung / Sản phẩm / Tổ chức thực hiện):\n"
        f"{act_lines}"
    )
    if template.exemplar:
        block += (
            "\n\nVÍ DỤ THAM KHẢO (chỉ học CẤU TRÚC và văn phong, TUYỆT ĐỐI KHÔNG "
            "copy nội dung vào output):\n"
            + json.dumps(template.exemplar, ensure_ascii=False)
        )
    return block


def generate_core(
    context: dict[str, Any],
    sources: list[dict[str, Any]] | None = None,
    template: LessonTemplate | None = None,
) -> tuple[dict[str, Any], bool]:
    template = template or get_template(context.get("template_id"))
    target = int(context.get("duration_minutes") or 45)
    prompt = (
        _context_block(context, sources)
        + _template_block(template)
        + "\n\nTạo phần LÕI giáo án bám đúng khung trên. Trả JSON đúng các khóa sau:\n"
        '{"lesson_overview": str, '
        '"objectives": {"kien_thuc": [str], "nang_luc": [str], "pham_chat": [str]}, '
        '"key_concepts": [str], "chemical_equations": [str], '
        '"procedure": [{"phase": str, "duration_minutes": int, "muc_tieu": str, '
        '"noi_dung": str, "san_pham": str, "to_chuc_thuc_hien": str}], '
        '"materials": [str], "safety_notes": [str], '
        '"differentiation": {"basic": str, "standard": str, "advanced": str}}\n'
        f"Yêu cầu: tổng duration_minutes của procedure ≈ {target} phút. "
        "Nếu bài có thí nghiệm/hóa chất thì safety_notes BẮT BUỘC không rỗng và "
        "chemical_equations nên có phương trình liên quan."
    )
    try:
        return call_json(_SYSTEM, prompt, model=get_settings().resolved_generator_model), False
    except LLMError:
        return mock_data.mock_core(context, template), True


def generate_materials(
    context: dict[str, Any], core: dict[str, Any]
) -> tuple[dict[str, Any], bool]:
    prompt = (
        _context_block(context, None)
        + "\n\nPHẦN LÕI ĐÃ TẠO (bám sát để làm học liệu):\n"
        + json.dumps(
            {k: core.get(k) for k in ("objectives", "key_concepts", "procedure")},
            ensure_ascii=False,
        )
        + "\n\nTạo HỌC LIỆU. Trả JSON đúng các khóa:\n"
        '{"worksheet": [{"section": str, "instructions": str, "items": [str]}], '
        '"slide_outline": [str], "homework": str}'
    )
    try:
        return call_json(_SYSTEM, prompt, model=get_settings().resolved_generator_model), False
    except LLMError:
        return mock_data.mock_materials(context, core), True


def generate_quiz(
    context: dict[str, Any], core: dict[str, Any]
) -> tuple[dict[str, Any], bool]:
    prompt = (
        _context_block(context, None)
        + "\n\nPHẦN LÕI ĐÃ TẠO (bám sát để ra đề):\n"
        + json.dumps(
            {k: core.get(k) for k in ("objectives", "key_concepts", "chemical_equations")},
            ensure_ascii=False,
        )
        + "\n\nTạo QUIZ + ĐÁP ÁN. Trả JSON đúng các khóa:\n"
        '{"quiz": [{"id": int, "question": str, "options": [str], "type": "multiple_choice"}], '
        '"answer_key": [{"id": int, "answer": str, "explanation": str}]}\n'
        "Yêu cầu: 5-10 câu, MỖI câu phải có 1 mục đáp án tương ứng theo id."
    )
    try:
        return call_json(_SYSTEM, prompt, model=get_settings().resolved_generator_model), False
    except LLMError:
        return mock_data.mock_quiz(context, core), True
