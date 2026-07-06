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
from src.services.rich_text import plain_if_rich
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
    "Bạn là trợ lý soạn giáo án cho giáo viên Hóa học THPT lớp 10 tại Việt Nam. "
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
        '"phieu_hoc_tap": [str], '
        '"phan_cap": {"ho_tro": str, "dat_yeu_cau": str, "mo_rong": str}}], '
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
        "phan_cap: CHỈ hoạt động Luyện tập BẮT BUỘC có phan_cap với 3 mức bài tập phân hóa "
        "bám nội dung bài: ho_tro (Mức hỗ trợ — câu hỏi cơ bản, có gợi ý, bảng điền khuyết "
        "hoặc ví dụ mẫu), dat_yeu_cau (Mức đạt yêu cầu — bài tập chuẩn phần lớn HS cần hoàn "
        "thành), mo_rong (Mức mở rộng/thử thách — yêu cầu giải thích sâu, liên hệ hoặc xử lý "
        "tình huống mới); các hoạt động KHÁC để phan_cap rỗng (cả 3 mức = \"\"). "
        "materials (mục II) liệt kê thiết bị dạy học & học liệu cần cho bài, ƯU TIÊN "
        "thiết bị/hóa chất giáo viên đã khai trong THÔNG TIN BÀI HỌC, không kê thiết bị "
        "xa lạ trường khó có. "
        "Nếu bài có thí nghiệm/hóa chất thì safety_notes BẮT BUỘC không rỗng và "
        "chemical_equations nên có phương trình liên quan."
    )
    return _llm_json(
        prompt,
        model=get_settings().resolved_core_model,
        no_key_fn=lambda: mock_data.mock_core(context, template),
        # Core là KHUNG cả giáo án: lỗi -> vẫn trả mock (rỗng sẽ phá draft + kéo regen lặp).
        on_error_fn=lambda: mock_data.mock_core(context, template),
        label="core",
    )


def review_skeleton(
    context: dict[str, Any],
    skeleton: dict[str, Any],
) -> tuple[bool, list[str]]:
    """LLM 'gác cổng' khung trước khi duyệt — bắt nội dung PHÁ HOẠI / lạc đề / vô nghĩa /
    thô tục mà luật đếm ký tự ở frontend không bắt được (ca ngữ nghĩa).

    Trả ``(ok, issues)``. Chỉ cờ khi khung RÕ RÀNG không phải kế hoạch bài dạy cho chủ đề
    đã cho — KHÔNG soi lỗi vụn về văn phong (tránh chặn nhầm GV thật). Không key / LLM lỗi
    -> **fail-open** (``True, []``): không chặn người dùng hợp lệ khi LLM hỏng; lớp luật
    deterministic + GV duyệt vẫn còn.
    """
    if not llm_available():
        logger.info("review_skeleton: chưa có API key thật -> bỏ qua (fail-open)")
        return True, []
    proc = [
        {k: plain_if_rich(s.get(k)) for k in ("phase", "muc_tieu", "noi_dung", "san_pham")}
        for s in (skeleton.get("procedure") or [])
    ]
    payload = {
        "objectives": skeleton.get("objectives"),
        "materials": skeleton.get("materials"),
        "procedure": proc,
    }
    prompt = (
        f"Tên bài: {context.get('lesson_name') or context.get('title', '')}\n"
        f"Môn: {context.get('subject', '')} · Khối: {context.get('grade_level', '')} · "
        f"Chủ đề: {context.get('unit_topic', '')}\n\n"
        "KHUNG GIÁO ÁN GIÁO VIÊN NHẬP (JSON):\n"
        + json.dumps(payload, ensure_ascii=False)
        + "\n\nBạn là người RÀ SOÁT đầu vào. Chỉ phát hiện nội dung RÕ RÀNG KHÔNG phải kế "
        "hoạch bài dạy cho bài học trên: lạc đề (nội dung của lĩnh vực/bài khác), vô nghĩa "
        "/ chữ ghép bừa, thô tục - phản cảm, hoặc văn bản cố ý chèn để phá. Các nội dung của các ô có sự liên quan với nhau hoặc trùng nhau thì chặn lại. TUYỆT ĐỐI KHÔNG "
        "cờ các lỗi nhỏ về văn phong, thiếu chi tiết hay diễn đạt vụng — nghi ngờ thì CHO QUA. "
        "Trả DUY NHẤT 1 JSON:\n"
        '{"ok": bool, "issues": [str]}\n'
        "ok=false nếu có ÍT NHẤT 1 trường rõ ràng vi phạm; issues = mô tả NGẮN từng chỗ kèm "
        'tên trường (vd "Mục tiêu — Về kiến thức: nội dung lạc đề, không liên quan bài"). '
        "ok=true thì issues=[]."
    )
    try:
        data = call_json(_SYSTEM, prompt, model=get_settings().resolved_review_model)
    except LLMError as exc:
        logger.warning("review_skeleton: LLM lỗi -> fail-open: %s", exc)
        return True, []
    ok = bool(data.get("ok", True))
    issues = [str(x) for x in (data.get("issues") or []) if str(x).strip()]
    if not ok and not issues:
        issues = ["Khung có nội dung không phù hợp với bài học."]
    return (True, []) if ok else (False, issues)


def _assign_phase_ids(procedure: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Gán phase_id ổn định cho mỗi hoạt động (hd1, hd2…) để proposals/selections/materials
    ở các bước sau khớp đúng hoạt động. Index-based: ổn định khi không đổi số/thứ tự HĐ."""
    out = []
    for i, step in enumerate(procedure or []):
        s = dict(step)
        s.setdefault("phase_id", f"hd{i + 1}")
        out.append(s)
    return out


def generate_skeleton(
    context: dict[str, Any],
    sources: list[dict[str, Any]] | None = None,
    template: LessonTemplate | None = None,
) -> tuple[dict[str, Any], bool]:
    """Bước 2 (flow) — sinh CHỈ KHUNG giáo án: mục tiêu + thiết bị *dự kiến* + tiến trình
    (mỗi hoạt động có muc_tieu/noi_dung/san_pham/duration + phase_id).

    KHÔNG sinh phiếu học tập, to_chuc_thuc_hien chi tiết, quiz — những thứ đó để các bước
    sau (đề xuất → chọn → sinh học liệu). Trả ``(skeleton, used_mock)``.
    """
    template = template or get_template(context.get("template_id"))
    exemplar = exemplars.select_exemplar(context)
    target = int(context.get("duration_minutes") or 45)
    prompt = (
        _context_block(context, sources)
        + _template_block(template, exemplar=exemplar)
        + "\n\nTạo KHUNG giáo án bám đúng khung trên. ĐÂY MỚI LÀ KHUNG — KHÔNG soạn phiếu "
        "học tập, KHÔNG viết tổ chức thực hiện chi tiết, KHÔNG ra quiz. "
        "Trả JSON đúng các khóa sau:\n"
        '{"lesson_overview": str, '
        '"objectives": {"kien_thuc": [str], "nang_luc": [str], "pham_chat": [str]}, '
        '"key_concepts": [str], "chemical_equations": [str], '
        '"procedure": [{"phase": str, "duration_minutes": int, "muc_tieu": str, '
        '"noi_dung": str, "san_pham": str}], '
        '"materials": [str]}\n'
        f"Yêu cầu: tổng duration_minutes của procedure ≈ {target} phút. "
        "materials (mục II) là DANH SÁCH DỰ KIẾN thiết bị dạy học & học liệu cần cho bài, "
        "ƯU TIÊN thiết bị/hóa chất giáo viên đã khai trong THÔNG TIN BÀI HỌC. "
        "Nếu bài có thí nghiệm/hóa chất thì chemical_equations nên có phương trình liên quan."
    )
    data, used_mock = _llm_json(
        prompt,
        model=get_settings().resolved_generator_model,
        no_key_fn=lambda: mock_data.mock_skeleton(context, template),
        # Khung là gốc cả flow: lỗi -> vẫn trả mock (rỗng sẽ phá toàn bộ bước sau).
        on_error_fn=lambda: mock_data.mock_skeleton(context, template),
        label="skeleton",
    )
    data["procedure"] = _assign_phase_ids(data.get("procedure") or [])
    return data, used_mock


def generate_skeleton_outline(
    context: dict[str, Any],
    sources: list[dict[str, Any]] | None = None,
    template: LessonTemplate | None = None,
) -> tuple[dict[str, Any], bool]:
    """Nấc 2 — ĐỢT 1 (outline): khung NHẸ để hiện nhanh cấu trúc. Như generate_skeleton nhưng
    hoạt động CHỈ có phase/duration/muc_tieu (KHÔNG b) nội dung, c) sản phẩm — điền ở đợt 2).

    Fallback (no key / lỗi) -> mock_skeleton ĐẦY ĐỦ: demo/lỗi nhận nội dung ngay, đợt 2 thành
    no-op. Trả ``(outline, used_mock)``.
    """
    template = template or get_template(context.get("template_id"))
    exemplar = exemplars.select_exemplar(context)
    target = int(context.get("duration_minutes") or 45)
    prompt = (
        _context_block(context, sources)
        + _template_block(template, exemplar=exemplar)
        + "\n\nTạo KHUNG giáo án bám đúng khung trên — làm NHANH. Ở phần procedure CHỈ liệt kê "
        "TÊN hoạt động và thời lượng (KHÔNG viết a) mục tiêu, b) nội dung, c) sản phẩm — để "
        "bước sau). Trả JSON đúng khóa:\n"
        '{"lesson_overview": str, '
        '"objectives": {"kien_thuc": [str], "nang_luc": [str], "pham_chat": [str]}, '
        '"key_concepts": [str], "chemical_equations": [str], '
        '"procedure": [{"phase": str, "duration_minutes": int}], '
        '"materials": [str]}\n'
        f"Yêu cầu: tổng duration_minutes của procedure ≈ {target} phút. materials (mục II) là "
        "DANH SÁCH DỰ KIẾN thiết bị dạy học & học liệu, ƯU TIÊN thiết bị/hóa chất GV đã khai."
    )
    data, used_mock = _llm_json(
        prompt,
        model=get_settings().resolved_generator_model,
        no_key_fn=lambda: mock_data.mock_skeleton(context, template),
        on_error_fn=lambda: mock_data.mock_skeleton(context, template),
        label="skeleton-outline",
    )
    data["procedure"] = _assign_phase_ids(data.get("procedure") or [])
    return data, used_mock


def fill_skeleton_details(
    context: dict[str, Any],
    outline: dict[str, Any],
    sources: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], bool]:
    """Nấc 2 — ĐỢT 2: điền a) MỤC TIÊU + b) NỘI DUNG + c) SẢN PHẨM cho MỌI hoạt động của outline
    trong 1 call (dùng outline làm ngữ cảnh chung để mạch lạc). Trả ``({"procedure":[{phase_id,
    muc_tieu,noi_dung,san_pham}]}, used_mock)``. Lỗi/không key -> rỗng (giữ outline, GV sinh lại)."""
    procedure = outline.get("procedure") or []
    if not procedure:
        return {"procedure": []}, False
    phases_block = json.dumps(
        [
            {
                "phase_id": s.get("phase_id"),
                "phase": s.get("phase"),
                "duration_minutes": s.get("duration_minutes"),
            }
            for s in procedure
        ],
        ensure_ascii=False,
    )
    prompt = (
        _context_block(context, sources)
        + "\n\nĐÂY LÀ KHUNG (tên + thời lượng từng hoạt động):\n"
        + phases_block
        + "\n\nVới MỖI hoạt động ở trên, viết ĐỦ 3 phần: a) MỤC TIÊU (1-2 câu), b) NỘI DUNG (mô tả "
        "hoạt động cụ thể), c) SẢN PHẨM (đầu ra mong đợi của học sinh) — bám sát nhau và bám SGK. "
        "GIỮ NGUYÊN phase_id. Trả JSON:\n"
        '{"procedure": [{"phase_id": str, "muc_tieu": str, "noi_dung": str, "san_pham": str}]}'
    )
    return _llm_json(
        prompt,
        model=get_settings().resolved_generator_model,
        no_key_fn=lambda: {"procedure": []},
        on_error_fn=lambda: {"procedure": []},
        label="skeleton-details",
    )


# Danh mục loại học liệu AI có thể đề xuất ở Bước 3 (flow). label hiển thị cho GV; chỉ các
# type trong đây mới hợp lệ (lọc bịa). Bước 6 (sinh học liệu) dispatch theo type này.
MATERIAL_TYPES: dict[str, str] = {
    "image": "Hình ảnh tình huống",
    "video": "Video minh họa",
    "phieu_hoc_tap": "Phiếu học tập",
    "so_do": "Sơ đồ / hình chưa hoàn chỉnh",
    "cau_hoi": "Bộ câu hỏi",
    "quiz": "Câu hỏi trắc nghiệm",
    "tinh_huong": "Tình huống vận dụng",
    "bang_kiem": "Bảng kiểm đánh giá",
    "tro_choi": "Trò chơi củng cố",
}


def propose_materials(
    context: dict[str, Any],
    skeleton: dict[str, Any],
    sources: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, list[dict[str, Any]]], bool]:
    """Bước 3 (flow) — AI ĐỀ XUẤT loại học liệu cho từng hoạt động (CHƯA sinh nội dung).

    Trả ``({phase_id: [proposal]}, used_mock)``; mỗi proposal có id ổn định + type (trong
    MATERIAL_TYPES) + label + purpose + duration_minutes. Chỉ gợi ý — GV chọn ở Bước 4.
    """
    procedure = skeleton.get("procedure") or []
    # Đưa CẢ c) Sản phẩm vào để AI gợi ý học liệu sát "đầu ra" mong đợi, không chỉ a)+b).
    phases_block = json.dumps(
        [
            {k: plain_if_rich(s.get(k)) for k in ("phase_id", "phase", "muc_tieu", "noi_dung", "san_pham")}
            for s in procedure
        ],
        ensure_ascii=False,
    )
    types_block = "\n".join(f"- {t}: {label}" for t, label in MATERIAL_TYPES.items())
    # Mục II (thiết bị & học liệu của bài) -> ưu tiên gợi ý thứ dùng được với đồ đang có.
    skel_materials = skeleton.get("materials") or []
    materials_block = (
        "\n\nTHIẾT BỊ & HỌC LIỆU CỦA BÀI (mục II — ưu tiên gợi ý học liệu khả thi với các "
        "thứ này, tránh đòi thiết bị trường khó có):\n- " + "\n- ".join(str(m) for m in skel_materials)
        if skel_materials
        else ""
    )
    prompt = (
        _context_block(context, sources)
        + "\n\nCÁC HOẠT ĐỘNG CỦA KHUNG GIÁO ÁN (giữ nguyên phase_id; mỗi hoạt động có a) Mục "
        "tiêu, b) Nội dung, c) Sản phẩm):\n"
        + phases_block
        + materials_block
        + "\n\nCÁC LOẠI HỌC LIỆU CHO PHÉP (chỉ dùng type trong danh sách này):\n"
        + types_block
        + "\n\nĐỀ XUẤT loại học liệu phù hợp cho TỪNG hoạt động — CHỈ gợi ý loại, KHÔNG "
        "soạn nội dung. Mỗi hoạt động 2-4 đề xuất bám MỤC TIÊU, NỘI DUNG và nhất là c) SẢN "
        "PHẨM mong đợi của hoạt động (chọn học liệu giúp HS tạo ra đúng sản phẩm đó). "
        "Trả DUY NHẤT 1 JSON đúng dạng:\n"
        '{"proposals": {"<phase_id>": [{"type": str, "label": str, "purpose": str, '
        '"duration_minutes": int}]}}\n'
        "type PHẢI thuộc danh sách trên; label ngắn gọn; purpose = 1 câu mục đích sư phạm."
    )
    data, used_mock = _llm_json(
        prompt,
        model=get_settings().resolved_materials_model,
        no_key_fn=lambda: {"proposals": mock_data.mock_proposals(context, skeleton)},
        on_error_fn=lambda: {"proposals": mock_data.mock_proposals(context, skeleton)},
        label="propose-materials",
    )
    raw = data.get("proposals") or {}
    return _normalize_proposals(raw, procedure), used_mock


def _normalize_proposals(
    raw: dict[str, Any], procedure: list[dict[str, Any]]
) -> dict[str, list[dict[str, Any]]]:
    """Lọc type hợp lệ + gán id ổn định cho mỗi đề xuất, chỉ giữ phase_id có trong khung."""
    valid_ids = {s.get("phase_id") for s in procedure if s.get("phase_id")}
    out: dict[str, list[dict[str, Any]]] = {}
    for phase_id, items in (raw or {}).items():
        if phase_id not in valid_ids or not isinstance(items, list):
            continue
        cleaned = []
        for i, it in enumerate(items):
            if not isinstance(it, dict):
                continue
            mtype = it.get("type")
            if mtype not in MATERIAL_TYPES:
                continue
            cleaned.append(
                {
                    "id": f"{phase_id}-{mtype}-{i + 1}",
                    "type": mtype,
                    "label": str(it.get("label") or MATERIAL_TYPES[mtype]),
                    "purpose": str(it.get("purpose") or ""),
                    "duration_minutes": int(it.get("duration_minutes") or 0),
                }
            )
        if cleaned:
            out[phase_id] = cleaned
    return out


# Bước 6 (flow): gợi ý cấu trúc student_view/teacher_view cho từng loại học liệu. LLM trả
# 2 view linh hoạt; hint giúp đúng "bản học sinh / bản giáo viên" của từng loại.
_MATERIAL_HINTS: dict[str, str] = {
    "image": (
        'student_view {"description": mô tả hình ảnh cần dùng, "questions": [câu hỏi gợi mở]}, '
        'teacher_view {"instructions": [các bước GV tổ chức]}'
    ),
    "video": (
        'student_view {"before": [câu hỏi trước khi xem], "during": [nhiệm vụ khi xem], '
        '"after": [câu hỏi sau khi xem]}, '
        'teacher_view {"offline_plan": [phương án khi mất mạng], "note": lưu ý sử dụng}'
    ),
    "phieu_hoc_tap": (
        'student_view {"tasks": [các nhiệm vụ/câu hỏi cho HS]}, '
        'teacher_view {"answers": [đáp án theo nhiệm vụ], "instructions": [hướng dẫn tổ chức], '
        '"differentiation": phân hóa cho HS yếu/giỏi}'
    ),
    "so_do": (
        'student_view {"description": mô tả sơ đồ chưa hoàn chỉnh, "blanks": [ô cần điền]}, '
        'teacher_view {"answers": [đáp án các ô]}'
    ),
    "cau_hoi": (
        'student_view {"questions": [câu hỏi]}, teacher_view {"answers": [đáp án/gợi ý trả lời]}'
    ),
    "quiz": (
        'student_view {"quiz": [{"id": int, "question": str, "options": [str]}]}, '
        'teacher_view {"answer_key": [{"id": int, "answer": str, "explanation": str}]}'
    ),
    "tinh_huong": (
        'student_view {"situation": tình huống thực tế, "product": yêu cầu sản phẩm}, '
        'teacher_view {"checklist": [tiêu chí đánh giá], "guidance": gợi ý chấm}'
    ),
    "bang_kiem": (
        'student_view {"criteria": [tiêu chí HS tự kiểm]}, '
        'teacher_view {"criteria": [{"tieu_chi": str}], "note": cách dùng}'
    ),
    "tro_choi": (
        'student_view {"rules": [luật chơi], "content": [nội dung câu hỏi/thẻ]}, '
        'teacher_view {"setup": [chuẩn bị], "answers": [đáp án nếu có]}'
    ),
}


# Trần phòng thủ cho các tham số ĐẾM trong config học liệu (khớp max bên frontend) —
# chặn giá trị vô lý lọt qua khi gọi API trực tiếp, không phụ thuộc validate ở UI.
_CONFIG_NUM_CAPS: dict[str, int] = {"so_cau": 10, "so_nhiem_vu": 10, "thoi_luong": 30}


def _sanitize_config(config: dict[str, Any] | None) -> dict[str, Any]:
    """Làm sạch config GV chọn trước khi nhồi vào prompt.

    Bỏ các tham số đếm ≤ 0 (vd ``so_cau=-1``) để LLM tự quyết số hợp lý thay vì bám số sai;
    kẹp các tham số đếm về trần ``_CONFIG_NUM_CAPS``. Bool/text giữ nguyên.
    """
    if not config:
        return {}
    clean: dict[str, Any] = {}
    for key, val in config.items():
        if isinstance(val, bool):
            clean[key] = val
        elif isinstance(val, int | float):
            n = int(round(val))
            if n <= 0:
                continue  # âm/0 vô nghĩa -> loại, để LLM tự quyết
            cap = _CONFIG_NUM_CAPS.get(key)
            clean[key] = min(n, cap) if cap is not None else n
        else:
            clean[key] = val
    return clean


def generate_material(
    material_type: str,
    context: dict[str, Any],
    activity: dict[str, Any],
    config: dict[str, Any] | None = None,
    sources: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], bool]:
    """Bước 6 (flow) — sinh NỘI DUNG 1 học liệu theo loại + cấu hình GV chọn.

    Trả ``({"student_view": {...}, "teacher_view": {...}}, used_mock)``. Loại lạ -> coi như
    phiếu học tập. Mỗi học liệu có cả bản học sinh và bản giáo viên (đáp án/hướng dẫn).
    """
    mtype = material_type if material_type in _MATERIAL_HINTS else "phieu_hoc_tap"
    hint = _MATERIAL_HINTS[mtype]
    label = MATERIAL_TYPES.get(mtype, "Học liệu")
    config = _sanitize_config(config)
    activity_block = json.dumps(
        {k: plain_if_rich(activity.get(k)) for k in ("phase", "muc_tieu", "noi_dung", "san_pham")},
        ensure_ascii=False,
    )
    config_block = (
        "\n\nCẤU HÌNH GIÁO VIÊN CHỌN (bám theo):\n" + json.dumps(config, ensure_ascii=False)
        if config
        else ""
    )
    prompt = (
        _context_block(context, sources)
        + f"\n\nHOẠT ĐỘNG CẦN SOẠN HỌC LIỆU:\n{activity_block}"
        + config_block
        + f"\n\nSoạn HỌC LIỆU loại “{label}” cho hoạt động trên, bám nội dung hoạt động + "
        "nguồn SGK. Trả DUY NHẤT 1 JSON gồm 2 khóa student_view (bản học sinh) và "
        f"teacher_view (bản giáo viên):\n{{{hint}}}\n"
        "Nội dung cụ thể, dùng được ngay; teacher_view PHẢI có đáp án/hướng dẫn tương ứng."
    )
    data, used_mock = _llm_json(
        prompt,
        model=get_settings().resolved_materials_model,
        no_key_fn=lambda: mock_data.mock_material(mtype, context, activity),
        on_error_fn=lambda: mock_data.mock_material(mtype, context, activity),
        label=f"material[{mtype}]",
    )
    student_view = data.get("student_view") or {}
    teacher_view = data.get("teacher_view") or {}

    # Học liệu loại ảnh: KHÔNG sinh ảnh bằng AI nữa — luôn để sẵn khóa image_url rỗng để editor
    # hiện "ô ảnh" cho GV TỰ DÁN/TẢI ảnh của mình. Bản in bỏ qua image_url rỗng nên không lủng củng.
    if mtype == "image":
        student_view.setdefault("image_url", "")
    # Học liệu loại video: để sẵn khóa video_url rỗng -> editor hiện ô để GV DÁN LINK video;
    # link tự được gắn vào giáo án (clickable trong preview, URL trong DOCX) khi đồng bộ.
    if mtype == "video":
        student_view.setdefault("video_url", "")

    return ({"student_view": student_view, "teacher_view": teacher_view}, used_mock)


def enrich_to_chuc(
    context: dict[str, Any],
    content: dict[str, Any],
    sources: list[dict[str, Any]] | None = None,
    skip_phases: set[str] | None = None,
) -> tuple[dict[str, Any], bool]:
    """Bước 8 (flow) — AI viết d) TỔ CHỨC THỰC HIỆN cho từng hoạt động, BÁM a/b/c + học liệu.

    Gộp 1 call cho cả procedure (đỡ RPM). Trả ``(content_mới, used_fallback)``: lỗi/không key
    -> trả content NGUYÊN VẸN (giữ văn bản mẫu rule-based của assemble) + True.

    ``skip_phases``: phase_id KHÔNG viết lại (đồng bộ lại thông minh — học liệu của hoạt động
    đó không đổi nên giữ d) hiện tại, kể cả phần GV đã sửa tay). Bỏ khỏi prompt luôn cho rẻ.
    """
    skip_phases = skip_phases or set()
    procedure = [
        s
        for s in (content.get("procedure") or [])
        if str(s.get("phase_id", "")) not in skip_phases
    ]
    if not procedure:
        return content, False

    approved = [m for m in (content.get("generated_materials") or []) if m.get("approved")]
    refs_by_phase: dict[str, list[str]] = {}
    for m in approved:
        ref = f"{m.get('title', '')} (Phụ lục {m.get('appendix_no', '')})"
        # Học liệu video có link GV dán -> kèm theo để LLM chèn vào ĐÚNG bước cho HS xem.
        video_url = (m.get("student_view") or {}).get("video_url") or ""
        if isinstance(video_url, str) and video_url.strip():
            ref += f" [video: {video_url.strip()}]"
        refs_by_phase.setdefault(m.get("phase_id", ""), []).append(ref)

    acts = [
        {
            "phase_id": s.get("phase_id"),
            "phase": s.get("phase"),
            "muc_tieu": plain_if_rich(s.get("muc_tieu")),
            "noi_dung": plain_if_rich(s.get("noi_dung")),
            "san_pham": plain_if_rich(s.get("san_pham")),
            "hoc_lieu": refs_by_phase.get(s.get("phase_id", ""), []),
        }
        for s in procedure
    ]
    prompt = (
        _context_block(context, sources)
        + "\n\nCÁC HOẠT ĐỘNG (mỗi hoạt động có a) Mục tiêu, b) Nội dung, c) Sản phẩm và "
        "danh sách học liệu đã chọn — đã đánh số phụ lục):\n"
        + json.dumps(acts, ensure_ascii=False)
        + "\n\nVới MỖI hoạt động, viết mục d) TỔ CHỨC THỰC HIỆN BÁM SÁT a) Mục tiêu, b) Nội "
        "dung, c) Sản phẩm của CHÍNH hoạt động đó (không chung chung). Trình bày theo 4 BƯỚC "
        "CV 5512, mỗi bước XUỐNG DÒNG (ký tự \\n): 'Bước 1: Chuyển giao nhiệm vụ', "
        "'Bước 2: Thực hiện nhiệm vụ', 'Bước 3: Báo cáo, thảo luận', 'Bước 4: Kết luận, đánh "
        "giá'. Mô tả cụ thể GV làm gì / HS làm gì để đạt mục tiêu và tạo ra sản phẩm. Khi hoạt "
        "động CÓ học liệu, DẪN CHIẾU đúng tên kèm '(Phụ lục N)' ở bước phù hợp. "
        "NẾU học liệu kèm '[video: <link>]', CHÈN nguyên văn đường link đó vào đúng bước cho HS "
        "xem video (vd: 'GV cho HS xem video tại: <link>'); KHÔNG bịa link khác. "
        'Trả DUY NHẤT 1 JSON: {"to_chuc": {"<phase_id>": "<nội dung 4 bước>"}}'
    )
    try:
        data = call_json(_SYSTEM, prompt, model=get_settings().resolved_generator_model)
    except LLMError as exc:
        logger.warning("enrich_to_chuc lỗi -> giữ văn bản mẫu: %s", exc)
        return content, True

    mapping = data.get("to_chuc") or {}
    new_proc: list[dict[str, Any]] = []
    # Lặp trên procedure ĐẦY ĐỦ (content) chứ không phải danh sách đã lọc — hoạt động skip
    # giữ nguyên vị trí + nội dung d) hiện tại.
    for s in content.get("procedure") or []:
        s2 = dict(s)
        txt = mapping.get(s.get("phase_id", ""))
        if (
            str(s.get("phase_id", "")) not in skip_phases
            and isinstance(txt, str)
            and txt.strip()
        ):
            s2["to_chuc_thuc_hien"] = txt.strip()
        new_proc.append(s2)
    out = dict(content)
    out["procedure"] = new_proc
    return out, False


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
            {k: plain_if_rich(step.get(k)) for k in ("phase", "muc_tieu", "noi_dung", "san_pham")},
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


def generate_phan_cap(
    context: dict[str, Any],
    step: dict[str, Any],
    sources: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, str], bool]:
    """Sinh phân cấp 3 mức bài tập cho hoạt động Luyện tập. Trả ``(phan_cap, used_mock)``."""
    prompt = (
        _context_block(context, sources)
        + "\n\nHOẠT ĐỘNG LUYỆN TẬP CẦN PHÂN CẤP BÀI TẬP:\n"
        + json.dumps(
            {k: plain_if_rich(step.get(k)) for k in ("phase", "muc_tieu", "noi_dung", "san_pham")},
            ensure_ascii=False,
        )
        + "\n\nTạo PHÂN CẤP 3 MỨC bài tập phân hóa cho hoạt động trên, bám nội dung + nguồn "
        "SGK. Trả JSON đúng dạng:\n"
        '{"ho_tro": str, "dat_yeu_cau": str, "mo_rong": str}\n'
        "ho_tro = Mức hỗ trợ (câu hỏi cơ bản, có gợi ý, bảng điền khuyết hoặc ví dụ mẫu); "
        "dat_yeu_cau = Mức đạt yêu cầu (bài tập chuẩn phần lớn HS cần hoàn thành); "
        "mo_rong = Mức mở rộng/thử thách (giải thích sâu, liên hệ hoặc xử lý tình huống mới)."
    )
    keys = ("ho_tro", "dat_yeu_cau", "mo_rong")
    try:
        data = call_json(_SYSTEM, prompt, model=get_settings().resolved_generator_model)
        if not all(isinstance(data.get(k), str) and data.get(k) for k in keys):
            raise LLMError("Output thiếu mức phân cấp")
        return {k: str(data[k]) for k in keys}, False
    except LLMError:
        topic = context.get("unit_topic") or context.get("title") or "bài học"
        return (
            {
                "ho_tro": f"Câu hỏi cơ bản về {topic}, có gợi ý từ khóa hoặc bảng điền khuyết theo mẫu.",
                "dat_yeu_cau": f"Bài tập chuẩn về {topic} mà phần lớn học sinh cần hoàn thành.",
                "mo_rong": f"Yêu cầu giải thích sâu, liên hệ thực tế hoặc xử lý tình huống mới liên quan {topic}.",
            },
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
        '"phieu_hoc_tap": [str], '
        '"phan_cap": {"ho_tro": str, "dat_yeu_cau": str, "mo_rong": str}}]'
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
