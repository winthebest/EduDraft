"""Export giáo án ra DOCX theo khung CV 5512 (Phụ lục IV) — công thức hóa học subscript."""
from __future__ import annotations

import io
import math
from typing import Any

from docx import Document as DocxDocument
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

from src.services.chem import formula_runs


def _add_chem(paragraph, text: str) -> None:
    """Thêm text vào paragraph, hạ chỉ số dưới cho chữ số trong công thức."""
    for segment, is_sub in formula_runs(str(text)):
        run = paragraph.add_run(segment)
        run.font.subscript = is_sub


def _heading(doc, text: str, level: int = 1) -> None:
    doc.add_heading(text, level=level)


def _bullets(doc, items: list[Any], chem: bool = False) -> None:
    for it in items:
        p = doc.add_paragraph(style="List Bullet")
        if chem:
            _add_chem(p, str(it))
        else:
            p.add_run(str(it))


def _labeled(doc, label: str, value: str, chem: bool = True) -> None:
    """Một đoạn dạng '<label>: <value>' với label in đậm."""
    p = doc.add_paragraph()
    p.add_run(f"{label}: ").bold = True
    if chem:
        _add_chem(p, str(value))
    else:
        p.add_run(str(value))


def _objectives_dict(objs: Any) -> dict[str, list[str]]:
    """Chuẩn hóa objectives về 3 phần CV 5512 (chấp nhận shape cũ là list)."""
    if isinstance(objs, dict):
        return {k: list(objs.get(k) or []) for k in ("kien_thuc", "nang_luc", "pham_chat")}
    return {"kien_thuc": list(objs or []), "nang_luc": [], "pham_chat": []}


def _periods(project: dict[str, Any]) -> str:
    """Số tiết: ưu tiên num_periods (FR-01), nếu chưa có thì suy từ thời lượng (45'/tiết)."""
    if project.get("num_periods"):
        return str(project["num_periods"])
    minutes = int(project.get("duration_minutes") or 45)
    return str(max(1, math.ceil(minutes / 45)))


def build_docx(
    project: dict[str, Any], draft: dict[str, Any], checklist: list[dict[str, Any]]
) -> bytes:
    doc = DocxDocument()
    doc.styles["Normal"].font.size = Pt(11)

    # --- Header CV 5512: Trường / Tổ / Giáo viên (để trống cho GV điền) ---
    head = doc.add_paragraph()
    head.add_run("Trường: ……………………………\tTổ: ……………………………")
    doc.add_paragraph("Họ và tên giáo viên: ……………………………")

    # --- Tên bài dạy + thông tin ---
    title = doc.add_heading(f"TÊN BÀI DẠY: {project.get('title', '')}", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    info = doc.add_paragraph()
    info.add_run(
        f"Môn học/Hoạt động giáo dục: {project.get('subject', 'Hóa học')}; "
        f"Lớp: {project.get('grade_level', '')}\n"
        f"Thời gian thực hiện: {_periods(project)} tiết"
    )

    warn = doc.add_paragraph()
    warn.add_run(
        "⚠ Bản nháp do AI tạo. Giáo viên cần kiểm tra phương trình, đáp án và "
        "an toàn thí nghiệm trước khi sử dụng."
    ).bold = True

    if draft.get("lesson_overview"):
        ov = doc.add_paragraph()
        ov.add_run(draft["lesson_overview"]).italic = True

    # --- I. MỤC TIÊU ---
    objs = _objectives_dict(draft.get("objectives"))
    _heading(doc, "I. MỤC TIÊU")
    for key, label in (
        ("kien_thuc", "1. Về kiến thức"),
        ("nang_luc", "2. Về năng lực"),
        ("pham_chat", "3. Về phẩm chất"),
    ):
        doc.add_paragraph(label, style="Heading 3")
        if objs[key]:
            _bullets(doc, objs[key])
        else:
            doc.add_paragraph("……")

    # --- II. THIẾT BỊ DẠY HỌC VÀ HỌC LIỆU ---
    _heading(doc, "II. THIẾT BỊ DẠY HỌC VÀ HỌC LIỆU")
    if draft.get("materials"):
        _bullets(doc, draft["materials"], chem=True)
    if draft.get("key_concepts"):
        doc.add_paragraph("Kiến thức trọng tâm:").bold = True
        _bullets(doc, draft["key_concepts"], chem=True)
    if draft.get("chemical_equations"):
        doc.add_paragraph("Phương trình / công thức liên quan:").bold = True
        _bullets(doc, draft["chemical_equations"], chem=True)
    if draft.get("safety_notes"):
        doc.add_paragraph("Lưu ý an toàn:").bold = True
        _bullets(doc, draft["safety_notes"])

    # --- III. TIẾN TRÌNH DẠY HỌC ---
    _heading(doc, "III. TIẾN TRÌNH DẠY HỌC")
    for idx, step in enumerate(draft.get("procedure", []) or [], start=1):
        phase = str(step.get("phase", "")) or f"Hoạt động {idx}"
        mins = step.get("duration_minutes", "")
        doc.add_paragraph(
            f"{phase} ({mins} phút)" if mins != "" else phase, style="Heading 3"
        )
        for key, label in (
            ("muc_tieu", "a) Mục tiêu"),
            ("noi_dung", "b) Nội dung"),
            ("san_pham", "c) Sản phẩm"),
            ("to_chuc_thuc_hien", "d) Tổ chức thực hiện"),
        ):
            if step.get(key):
                _labeled(doc, label, step[key])
        # Tương thích ngược draft shape cũ (teacher/student)
        for key, label in (
            ("teacher_activity", "Hoạt động GV"),
            ("student_activity", "Hoạt động HS"),
        ):
            if step.get(key):
                _labeled(doc, label, step[key])

    # --- Định hướng phân hóa (gắn với CV 5512) ---
    diff = draft.get("differentiation") or {}
    if any(diff.get(k) for k in ("basic", "standard", "advanced")):
        _heading(doc, "IV. ĐỊNH HƯỚNG PHÂN HÓA")
        for key, label in (("basic", "Cơ bản"), ("standard", "Trung bình"), ("advanced", "Nâng cao")):
            if diff.get(key):
                _labeled(doc, label, diff[key], chem=False)

    # --- PHỤ LỤC: học liệu bổ sung (ngoài khung CV 5512) ---
    has_appendix = any(
        draft.get(k) for k in ("worksheet", "quiz", "answer_key", "slide_outline", "homework")
    )
    if has_appendix:
        _heading(doc, "PHỤ LỤC — HỌC LIỆU & ĐÁNH GIÁ")

        if draft.get("worksheet"):
            _heading(doc, "Phiếu học tập", level=2)
            for sec in draft["worksheet"]:
                doc.add_paragraph(sec.get("section", ""), style="Heading 3")
                if sec.get("instructions"):
                    doc.add_paragraph(sec["instructions"]).italic = True
                _bullets(doc, sec.get("items", []), chem=True)

        if draft.get("quiz"):
            _heading(doc, "Câu hỏi kiểm tra nhanh", level=2)
            for q in draft["quiz"]:
                p = doc.add_paragraph()
                p.add_run(f"Câu {q.get('id', '')}: ").bold = True
                _add_chem(p, q.get("question", ""))
                for opt in q.get("options", []):
                    _add_chem(doc.add_paragraph(style="List Bullet"), str(opt))

        if draft.get("answer_key"):
            _heading(doc, "Đáp án / hướng dẫn chấm", level=2)
            for a in draft["answer_key"]:
                p = doc.add_paragraph()
                p.add_run(f"Câu {a.get('id', '')}: {a.get('answer', '')}. ").bold = True
                _add_chem(p, a.get("explanation", ""))

        if draft.get("slide_outline"):
            _heading(doc, "Gợi ý slide", level=2)
            _bullets(doc, draft["slide_outline"])

        if draft.get("homework"):
            _heading(doc, "Bài tập về nhà", level=2)
            _add_chem(doc.add_paragraph(), draft["homework"])

    # --- Bảng kiểm chất lượng (EduDraft, không thuộc CV 5512) ---
    if checklist:
        _heading(doc, "BẢNG KIỂM CHẤT LƯỢNG (EduDraft)")
        table = doc.add_table(rows=1, cols=3)
        table.style = "Light Grid Accent 1"
        hdr = table.rows[0].cells
        for i, h in enumerate(["Tiêu chí", "Kết quả", "Ghi chú"]):
            hdr[i].paragraphs[0].add_run(h).bold = True
        for item in checklist:
            cells = table.add_row().cells
            cells[0].text = item.get("label", "")
            cells[1].text = item.get("status", "").upper()
            cells[2].text = item.get("suggestion") or item.get("explanation", "")

    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()
