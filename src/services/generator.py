"""Generator 3 nhóm call (mục 10). Mỗi nhóm tự fallback mock khi LLM lỗi.

- Call 1 (core): overview, objectives, key_concepts, chemical_equations,
  procedure (mỗi hoạt động kèm phieu_hoc_tap nếu có), materials, safety_notes,
  differentiation.
- Call 2 (học liệu): slide_outline, homework. (Phiếu học tập KHÔNG ở đây — nằm trong
  procedure của Call 1 để gắn đúng hoạt động, hết lệch.)
- Call 3 (quiz): quiz, answer_key.

Call 2/3 nhận output Call 1 + nguồn SGK (sources) để học liệu/quiz bám SGK trực tiếp.

``materials`` (mục II — Thiết bị dạy học & học liệu) do AI đề xuất từ bài học + nguồn
SGK, ưu tiên thiết bị/hóa chất giáo viên đã khai trong context; giáo viên rà & sửa ở
editor. Call 2 dùng chính ``materials`` của core làm ràng buộc để học liệu bám đồ trong
giáo án.
"""
from __future__ import annotations

import json
import logging
from collections.abc import Callable
from typing import Any

from src.config import get_settings
from src.models.schemas import LessonTemplate
from src.services import exemplars, mock_data
from src.services.llm import LLMError, call_json, llm_available
from src.services.templates import get_template

logger = logging.getLogger(__name__)


def _llm_json(
    prompt: str,
    *,
    model: str,
    no_key_fn: Callable[[], dict[str, Any]],
    on_error_fn: Callable[[], dict[str, Any]],
    label: str,
) -> tuple[dict[str, Any], bool]:
    """Gọi LLM JSON với 2 nhánh fallback KHÁC NHAU (trả ``(data, used_fallback)``):

    - **Chưa có API key thật** (demo/test) -> ``no_key_fn()`` (nội dung mẫu hợp lệ).
    - **Có key nhưng LLM lỗi** (429/timeout/parse sau retry) -> ``on_error_fn()`` (thường là
      RỖNG, để KHÔNG hiện nội dung GIẢ như thật; người dùng biết mà bấm sinh lại).

    Mọi nhánh fallback đều LOG rõ lý do (key/lỗi) kèm ``label`` để trace ngược khi rơi mock.
    """
    if not llm_available():
        logger.info("generator[%s]: chưa có API key thật -> dùng nội dung mẫu (demo)", label)
        return no_key_fn(), True
    try:
        return call_json(_SYSTEM, prompt, model=model), False
    except LLMError as exc:
        logger.warning(
            "generator[%s]: LLM lỗi DÙ CÓ KEY -> trả fallback (không nội dung giả): %s",
            label,
            exc,
        )
        return on_error_fn(), True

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
        def _label(s: dict[str, Any]) -> str:
            # content_type (nếu có) cho LLM biết nguồn này thuộc loại nào (kiến thức / bài
            # tập / khởi động...) để dùng đúng mục giáo án.
            ctype = s.get("content_type", "")
            tag = f" · {ctype}" if ctype else ""
            return f"({s.get('filename', '')} — {s.get('heading', '')}{tag})"

        src = "\n\n".join(
            f"[{i + 1}] {_label(s)}\n{s.get('text', '')}" for i, s in enumerate(sources)
        )
        block += "\n\nTÀI LIỆU NGUỒN (ưu tiên bám sát, không bịa thông tin trái nguồn):\n" + src
    return block


def _template_block(template: LessonTemplate, exemplar: Any = None) -> str:
    """Khối 'KHUNG GIÁO ÁN BẮT BUỘC' + exemplar (few-shot) cho prompt (FR-03).

    ``exemplar``: mẫu chọn động từ ``resources/exemplars/`` (cùng loại bài, đã né bài
    trùng). Không truyền -> dùng exemplar tĩnh trong template (cv5512.json).
    """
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
    chosen = exemplar if exemplar is not None else template.exemplar
    if chosen:
        block += (
            "\n\nVÍ DỤ THAM KHẢO (chỉ học CẤU TRÚC và văn phong, TUYỆT ĐỐI KHÔNG "
            "copy nội dung vào output):\n"
            + json.dumps(chosen, ensure_ascii=False)
        )
    return block


def generate_core(
    context: dict[str, Any],
    sources: list[dict[str, Any]] | None = None,
    template: LessonTemplate | None = None,
) -> tuple[dict[str, Any], bool]:
    template = template or get_template(context.get("template_id"))
    exemplar = exemplars.select_exemplar(context)
    target = int(context.get("duration_minutes") or 45)
    prompt = (
        _context_block(context, sources)
        + _template_block(template, exemplar=exemplar)
        + "\n\nTạo phần LÕI giáo án bám đúng khung trên. Trả JSON đúng các khóa sau:\n"
        '{"lesson_overview": str, '
        '"objectives": {"kien_thuc": [str], "nang_luc": [str], "pham_chat": [str]}, '
        '"key_concepts": [str], "chemical_equations": [str], '
        '"procedure": [{"phase": str, "duration_minutes": int, "muc_tieu": str, '
        '"noi_dung": str, "san_pham": str, "to_chuc_thuc_hien": str, '
        '"phieu_hoc_tap": [str]}], '
        '"materials": [str], "safety_notes": [str], '
        '"differentiation": {"basic": str, "standard": str, "advanced": str}}\n'
        f"Yêu cầu: tổng duration_minutes của procedure ≈ {target} phút. "
        "Mỗi hoạt động: to_chuc_thuc_hien trình bày theo 4 BƯỚC, mỗi bước XUỐNG DÒNG "
        "(dùng ký tự \\n): 'Bước 1: Chuyển giao nhiệm vụ', 'Bước 2: Thực hiện nhiệm vụ', "
        "'Bước 3: Báo cáo, thảo luận', 'Bước 4: Kết luận, đánh giá'; còn san_pham là dự "
        "kiến sản phẩm/đáp án mong đợi của HS. "
        "phieu_hoc_tap: hoạt động Hình thành kiến thức và Luyện tập BẮT BUỘC có "
        "phieu_hoc_tap KHÔNG rỗng (2-4 câu hỏi/nhiệm vụ CỤ THỂ bám nội dung hoạt động + "
        "nguồn SGK); hoạt động Khởi động/Mở đầu KHÔNG dùng phiếu (phieu_hoc_tap=[]); "
        "Vận dụng tùy chọn. "
        "materials (mục II) liệt kê thiết bị dạy học & học liệu cần cho bài, ƯU TIÊN "
        "thiết bị/hóa chất giáo viên đã khai trong THÔNG TIN BÀI HỌC, không kê thiết bị "
        "xa lạ trường khó có. "
        "Nếu bài có thí nghiệm/hóa chất thì safety_notes BẮT BUỘC không rỗng và "
        "chemical_equations nên có phương trình liên quan."
    )
    return _llm_json(
        prompt,
        model=get_settings().resolved_generator_model,
        no_key_fn=lambda: mock_data.mock_core(context, template),
        # Core là KHUNG cả giáo án: lỗi -> vẫn trả mock (rỗng sẽ phá draft + kéo regen lặp).
        on_error_fn=lambda: mock_data.mock_core(context, template),
        label="core",
    )


# Khi LLM lỗi DÙ có key: trả khung RỖNG (không quiz/học liệu giả như thật) -> FE hiện trống
# + cảnh báo "bấm sinh lại", người dùng không vô tình ship nội dung mẫu.
def _empty_materials() -> dict[str, Any]:
    return {"slide_outline": [], "homework": ""}


def _empty_quiz() -> dict[str, Any]:
    return {"quiz": [], "answer_key": []}


def _materials_block(context: dict[str, Any], core: dict[str, Any], sources) -> str:
    """Phần prompt sinh HỌC LIỆU (slide_outline + homework) — KHÔNG phiếu (phiếu ở procedure)."""
    materials = core.get("materials") or []
    constraint = (
        "\n\nTHIẾT BỊ & HỌC LIỆU CỦA BÀI (mục II — chỉ dựng học liệu dựa trên các thứ "
        "này, KHÔNG đòi hỏi thiết bị ngoài danh sách):\n- "
        + "\n- ".join(str(m) for m in materials)
        if materials
        else ""
    )
    core_block = json.dumps(
        {
            k: core.get(k)
            for k in ("objectives", "key_concepts", "procedure", "chemical_equations", "safety_notes")
        },
        ensure_ascii=False,
    )
    return (
        _context_block(context, sources)
        + "\n\nPHẦN LÕI ĐÃ TẠO (bám sát để làm học liệu):\n"
        + core_block
        + constraint
    )


def _quiz_task() -> str:
    return (
        "\n\nTạo QUIZ + ĐÁP ÁN. Trả JSON đúng các khóa:\n"
        '{"quiz": [{"id": int, "question": str, "options": [str], "type": "multiple_choice"}], '
        '"answer_key": [{"id": int, "answer": str, "explanation": str}]}\n'
        "Yêu cầu: 5-10 câu, MỖI câu phải có 1 mục đáp án tương ứng theo id."
    )


def _materials_task() -> str:
    return (
        "\n\nTạo HỌC LIỆU (KHÔNG sinh phiếu học tập — phiếu đã nằm trong từng hoạt động ở "
        "procedure). Trả JSON đúng các khóa:\n"
        '{"slide_outline": [str], "homework": str}'
    )


def generate_materials(
    context: dict[str, Any],
    core: dict[str, Any],
    sources: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], bool]:
    """Call 2 (học liệu) riêng — dùng cho regen từng nhóm. Luồng chính dùng generate_extras."""
    return _llm_json(
        _materials_block(context, core, sources) + _materials_task(),
        model=get_settings().resolved_materials_model,
        no_key_fn=lambda: mock_data.mock_materials(context, core),
        on_error_fn=_empty_materials,
        label="materials",
    )


def generate_quiz(
    context: dict[str, Any],
    core: dict[str, Any],
    sources: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], bool]:
    """Call 3 (quiz) riêng — dùng cho regen từng nhóm. Luồng chính dùng generate_extras."""
    prompt = (
        _context_block(context, sources)
        + "\n\nPHẦN LÕI ĐÃ TẠO (bám sát để ra đề):\n"
        + json.dumps(
            {k: core.get(k) for k in ("objectives", "key_concepts", "procedure", "chemical_equations")},
            ensure_ascii=False,
        )
        + _quiz_task()
    )
    return _llm_json(
        prompt,
        model=get_settings().resolved_quiz_model,
        no_key_fn=lambda: mock_data.mock_quiz(context, core),
        on_error_fn=_empty_quiz,
        label="quiz",
    )


def generate_extras(
    context: dict[str, Any],
    core: dict[str, Any],
    sources: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], bool]:
    """GỘP Call 2 (học liệu) + Call 3 (quiz) thành 1 call (model flash).

    Cả 2 chỉ phụ thuộc ``core`` + ``sources`` nên ghép 1 prompt trả đủ 4 khóa
    ``slide_outline/homework/quiz/answer_key``. Lợi: 1 request thay vì 2 song song ->
    bớt đụng rate-limit (nguyên nhân quiz hay rơi mock). Output schema từng field GIỮ NGUYÊN
    nên merge/export/FE không đổi. Trả ``(data, used_fallback)``; lỗi-có-key -> rỗng cả cụm.
    """
    prompt = (
        _materials_block(context, core, sources)
        + "\n\nTạo CẢ học liệu LẪN quiz cho bài. Trả DUY NHẤT 1 JSON đúng các khóa:\n"
        '{"slide_outline": [str], "homework": str, '
        '"quiz": [{"id": int, "question": str, "options": [str], "type": "multiple_choice"}], '
        '"answer_key": [{"id": int, "answer": str, "explanation": str}]}\n'
        "Học liệu KHÔNG sinh phiếu học tập (phiếu nằm trong procedure). "
        "Quiz: 5-10 câu, MỖI câu có 1 mục đáp án tương ứng theo id."
    )
    return _llm_json(
        prompt,
        model=get_settings().resolved_materials_model,
        no_key_fn=lambda: {**mock_data.mock_materials(context, core), **mock_data.mock_quiz(context, core)},
        on_error_fn=lambda: {**_empty_materials(), **_empty_quiz()},
        label="extras(materials+quiz)",
    )


def generate_phieu(
    context: dict[str, Any],
    step: dict[str, Any],
    sources: list[dict[str, Any]] | None = None,
) -> tuple[list[str], bool]:
    """Sinh phiếu học tập cho MỘT hoạt động (gọi từ editor). Trả ``(items, used_mock)``."""
    prompt = (
        _context_block(context, sources)
        + "\n\nHOẠT ĐỘNG CẦN SOẠN PHIẾU HỌC TẬP:\n"
        + json.dumps(
            {k: step.get(k) for k in ("phase", "muc_tieu", "noi_dung", "san_pham")},
            ensure_ascii=False,
        )
        + "\n\nTạo PHIẾU HỌC TẬP cho hoạt động trên. Trả JSON đúng dạng:\n"
        '{"phieu_hoc_tap": [str]}\n'
        "Mỗi phần tử là 1 câu hỏi/nhiệm vụ cụ thể cho HS, bám nội dung hoạt động + nguồn SGK."
    )
    try:
        data = call_json(_SYSTEM, prompt, model=get_settings().resolved_generator_model)
        items = data.get("phieu_hoc_tap")
        if not isinstance(items, list):
            raise LLMError("Output thiếu phieu_hoc_tap")
        return [str(x) for x in items], False
    except LLMError:
        topic = context.get("unit_topic") or context.get("title") or "bài học"
        return (
            [
                f"Trình bày khái niệm trọng tâm của {topic}.",
                f"Hoàn thành bài tập vận dụng liên quan đến {topic}.",
            ],
            True,
        )


# --------------------------------------------------------------------------- #
# Sinh lại từng cột (per-field regenerate) — giữ nguyên các cột khác
# --------------------------------------------------------------------------- #

# Dạng JSON của từng field (trùng với các call gốc) để LLM trả đúng shape.
_FIELD_SHAPES: dict[str, str] = {
    "lesson_overview": '"lesson_overview": str',
    "objectives": '"objectives": {"kien_thuc": [str], "nang_luc": [str], "pham_chat": [str]}',
    "key_concepts": '"key_concepts": [str]',
    "chemical_equations": '"chemical_equations": [str]',
    "procedure": (
        '"procedure": [{"phase": str, "duration_minutes": int, "muc_tieu": str, '
        '"noi_dung": str, "san_pham": str, "to_chuc_thuc_hien": str, '
        '"phieu_hoc_tap": [str]}]'
    ),
    "materials": '"materials": [str]',
    "safety_notes": '"safety_notes": [str]',
    "differentiation": '"differentiation": {"basic": str, "standard": str, "advanced": str}',
    "slide_outline": '"slide_outline": [str]',
    "homework": '"homework": str',
    "quiz": '"quiz": [{"id": int, "question": str, "options": [str], "type": "multiple_choice"}]',
    "answer_key": '"answer_key": [{"id": int, "answer": str, "explanation": str}]',
}

# Nhóm generator sở hữu field -> dùng cho mock fallback khi LLM lỗi.
_FIELD_GROUP: dict[str, str] = {
    "lesson_overview": "core", "objectives": "core", "key_concepts": "core",
    "chemical_equations": "core", "procedure": "core", "materials": "core",
    "safety_notes": "core", "differentiation": "core",
    "slide_outline": "materials", "homework": "materials",
    "quiz": "quiz", "answer_key": "quiz",
}

SUPPORTED_FIELDS = frozenset(_FIELD_SHAPES)


def _mock_field(field: str, context: dict[str, Any], draft: dict[str, Any]) -> Any:
    group = _FIELD_GROUP[field]
    if group == "core":
        data = mock_data.mock_core(context, get_template(context.get("template_id")))
    elif group == "materials":
        data = mock_data.mock_materials(context, draft)
    else:
        data = mock_data.mock_quiz(context, draft)
    return data.get(field)


def generate_field(
    field: str,
    context: dict[str, Any],
    draft: dict[str, Any],
    sources: list[dict[str, Any]] | None = None,
) -> tuple[Any, str, bool]:
    """Sinh lại DUY NHẤT một field, giữ nhất quán với phần còn lại của draft.

    Trả ``(value, citation, used_mock)``. ``citation`` là trích dẫn ngắn từ tài liệu
    nguồn làm căn cứ (rỗng nếu nguồn không đề cập). LLM lỗi -> mock của nhóm sở hữu.
    """
    if field not in _FIELD_SHAPES:
        raise ValueError(f"Field không hỗ trợ sinh lại: {field}")

    # Tóm tắt draft hiện tại để LLM bám phong cách/nội dung các cột khác.
    context_keys = ("objectives", "key_concepts", "procedure", "chemical_equations")
    draft_summary = json.dumps(
        {k: draft.get(k) for k in context_keys if draft.get(k)}, ensure_ascii=False
    )
    shape = _FIELD_SHAPES[field]
    prompt = (
        _context_block(context, sources)
        + "\n\nCÁC PHẦN ĐÃ CÓ CỦA GIÁO ÁN (giữ nhất quán, KHÔNG sửa các phần này):\n"
        + draft_summary
        + f'\n\nChỉ sinh lại mục "{field}". Trả JSON đúng dạng:\n'
        + "{" + shape + ', "citation": str}\n'
        + 'citation = trích dẫn NGẮN (1 câu) từ "TÀI LIỆU NGUỒN" làm căn cứ cho mục '
        + 'này; nếu nguồn không đề cập thì để "". Không bịa nguồn.'
    )
    try:
        data = call_json(_SYSTEM, prompt, model=get_settings().resolved_generator_model)
        if field not in data:
            raise LLMError("Output thiếu field yêu cầu")
        return data[field], str(data.get("citation") or ""), False
    except LLMError:
        return _mock_field(field, context, draft), "", True
