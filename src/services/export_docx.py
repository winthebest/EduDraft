"""Export giáo án ra DOCX (mục 6.8) — công thức hóa học dùng run subscript."""
from __future__ import annotations

import io
from typing import Any

from docx import Document as DocxDocument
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


def build_docx(
    project: dict[str, Any], draft: dict[str, Any], checklist: list[dict[str, Any]]
) -> bytes:
    doc = DocxDocument()
    doc.styles["Normal"].font.size = Pt(11)

    # Title + info
    doc.add_heading(project.get("title", "Giáo án"), level=0)
    info = doc.add_paragraph()
    info.add_run(
        f"Môn: {project.get('subject', 'Hóa học')}  |  "
        f"Lớp: {project.get('grade_level', '')}  |  "
        f"Thời lượng: {project.get('duration_minutes', 45)} phút  |  "
        f"Chủ đề: {project.get('unit_topic', '')}"
    ).italic = True
    warn = doc.add_paragraph()
    wr = warn.add_run(
        "⚠ Bản nháp do AI tạo. Giáo viên cần kiểm tra phương trình, đáp án và "
        "an toàn thí nghiệm trước khi sử dụng."
    )
    wr.bold = True

    # Overview
    if draft.get("lesson_overview"):
        _heading(doc, "1. Tổng quan bài học")
        doc.add_paragraph(draft["lesson_overview"])

    # Objectives — CV 5512 tách 3 phần (kiến thức / năng lực / phẩm chất)
    objs = draft.get("objectives")
    if objs:
        _heading(doc, "2. Mục tiêu")
        if isinstance(objs, dict):
            for key, label in (
                ("kien_thuc", "1. Về kiến thức"),
                ("nang_luc", "2. Về năng lực"),
                ("pham_chat", "3. Về phẩm chất"),
            ):
                vals = objs.get(key) or []
                if vals:
                    doc.add_paragraph(label, style="Heading 3")
                    _bullets(doc, vals)
        else:
            _bullets(doc, objs)

    # Key concepts + equations
    if draft.get("key_concepts") or draft.get("chemical_equations"):
        _heading(doc, "3. Kiến thức trọng tâm & công thức")
        if draft.get("key_concepts"):
            _bullets(doc, draft["key_concepts"], chem=True)
        if draft.get("chemical_equations"):
            doc.add_paragraph("Phương trình/công thức:").bold = True
            _bullets(doc, draft["chemical_equations"], chem=True)

    # Procedure — CV 5512: mỗi hoạt động có a) Mục tiêu b) Nội dung c) Sản phẩm d) Tổ chức
    if draft.get("procedure"):
        _heading(doc, "4. Tiến trình dạy học")
        for step in draft["procedure"]:
            phase = str(step.get("phase", "")) or "Hoạt động"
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
                val = step.get(key)
                if val:
                    p = doc.add_paragraph()
                    p.add_run(f"{label}: ").bold = True
                    _add_chem(p, str(val))
            # Tương thích ngược: draft shape cũ (GV/HS)
            for key, label in (
                ("teacher_activity", "Hoạt động GV"),
                ("student_activity", "Hoạt động HS"),
            ):
                val = step.get(key)
                if val:
                    p = doc.add_paragraph()
                    p.add_run(f"{label}: ").bold = True
                    _add_chem(p, str(val))

    # Materials
    if draft.get("materials"):
        _heading(doc, "5. Dụng cụ, hóa chất, thiết bị")
        _bullets(doc, draft["materials"], chem=True)

    # Safety
    if draft.get("safety_notes"):
        _heading(doc, "6. Lưu ý an toàn")
        _bullets(doc, draft["safety_notes"])

    # Differentiation
    diff = draft.get("differentiation") or {}
    if any(diff.get(k) for k in ("basic", "standard", "advanced")):
        _heading(doc, "7. Phân hóa")
        for key, label in (("basic", "Cơ bản"), ("standard", "Trung bình"), ("advanced", "Nâng cao")):
            if diff.get(key):
                p = doc.add_paragraph()
                p.add_run(f"{label}: ").bold = True
                p.add_run(diff[key])

    # Worksheet
    if draft.get("worksheet"):
        _heading(doc, "8. Phiếu học tập")
        for sec in draft["worksheet"]:
            doc.add_paragraph(sec.get("section", ""), style="Heading 3")
            if sec.get("instructions"):
                doc.add_paragraph(sec["instructions"]).italic = True
            _bullets(doc, sec.get("items", []), chem=True)

    # Quiz
    if draft.get("quiz"):
        _heading(doc, "9. Câu hỏi kiểm tra nhanh")
        for q in draft["quiz"]:
            p = doc.add_paragraph()
            p.add_run(f"Câu {q.get('id', '')}: ").bold = True
            _add_chem(p, q.get("question", ""))
            for opt in q.get("options", []):
                op = doc.add_paragraph(style="List Bullet")
                _add_chem(op, str(opt))

    # Answer key
    if draft.get("answer_key"):
        _heading(doc, "10. Đáp án / hướng dẫn chấm")
        for a in draft["answer_key"]:
            p = doc.add_paragraph()
            p.add_run(f"Câu {a.get('id', '')}: {a.get('answer', '')}. ").bold = True
            _add_chem(p, a.get("explanation", ""))

    # Slide outline
    if draft.get("slide_outline"):
        _heading(doc, "11. Slide outline")
        _bullets(doc, draft["slide_outline"])

    # Homework
    if draft.get("homework"):
        _heading(doc, "12. Bài tập về nhà")
        _add_chem(doc.add_paragraph(), draft["homework"])

    # Checklist summary
    if checklist:
        _heading(doc, "13. Quality checklist")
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
