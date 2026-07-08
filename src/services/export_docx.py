"""Export giáo án ra DOCX theo khung CV 5512 (Phụ lục IV) — công thức hóa học subscript."""

from __future__ import annotations

import base64
import io
import math
import re
from typing import Any

from docx import Document as DocxDocument
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

from src.services.chem import formula_runs
from src.services.rich_text import is_rich, plain

# Chuẩn trình bày giáo án VN: Times New Roman 13, A4, lề 2/2/3/2 cm, heading đen đậm.
_BODY_FONT = "Times New Roman"
_BODY_SIZE = 13


def _new_doc() -> DocxDocument:
    """Tạo Document đã set font/cỡ/lề/heading theo chuẩn giáo án VN (thay style Office mặc định)."""
    doc = DocxDocument()
    normal = doc.styles["Normal"]
    normal.font.name = _BODY_FONT
    normal.font.size = Pt(_BODY_SIZE)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.15
    # Heading về Times New Roman, ĐEN, đậm (bỏ xanh Calibri Light của Office).
    for name, size in (("Title", 16), ("Heading 1", 14), ("Heading 2", 13), ("Heading 3", 13)):
        try:
            st = doc.styles[name]
        except KeyError:
            continue
        st.font.name = _BODY_FONT
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = RGBColor(0, 0, 0)
        st.paragraph_format.space_before = Pt(6)
        st.paragraph_format.space_after = Pt(4)
    sec = doc.sections[0]
    sec.page_height, sec.page_width = Cm(29.7), Cm(21)  # A4 dọc
    sec.top_margin, sec.bottom_margin = Cm(2), Cm(2)
    sec.left_margin, sec.right_margin = Cm(3), Cm(2)  # lề trái 3cm để đóng tập
    return doc


def _add_chem(paragraph: Any, text: str) -> None:
    """Thêm text vào paragraph, hạ chỉ số dưới cho chữ số trong công thức."""
    for segment, is_sub in formula_runs(str(text)):
        run = paragraph.add_run(segment)
        run.font.subscript = is_sub


# --------------------------------------------------------------------------- #
# Rich text (RTE) -> docx: walker cho subset HTML khóa theo chuẩn 5512
# (xem src/services/rich_text.py). Tag: p/br, strong/b, em/i, u, s/strike/del,
# mark (tô nền vàng), sub/sup, span[style màu], ul/ol/li, a[href].
# --------------------------------------------------------------------------- #

_RT_HEX_RE = re.compile(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
_RT_RGB_RE = re.compile(r"rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)")


def _rt_css_color(style: str, prop: str) -> RGBColor | None:
    """Đọc màu từ inline style ('color'/'background-color'). Không parse được -> None."""
    # (?<![-\w]) để 'color' không khớp nhầm vào giữa 'background-color'.
    m = re.search(r"(?<![-\w])" + re.escape(prop) + r"\s*:\s*([^;]+)", style or "")
    if not m:
        return None
    value = m.group(1).strip()
    hx = _RT_HEX_RE.search(value)
    if hx:
        h = hx.group(1)
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    rgb = _RT_RGB_RE.search(value)
    if rgb:
        r, g, b = (min(255, int(x)) for x in rgb.groups())
        return RGBColor(r, g, b)
    return None


def _rt_text_runs(par: Any, text: str, marks: dict, chem: bool) -> None:
    """1 đoạn text -> run có định dạng; vẫn tự hạ subscript công thức hóa (trừ khi
    đoạn đó đã nằm trong sub/sup do GV tự đặt)."""
    if chem and not (marks.get("sub") or marks.get("sup")):
        segments = formula_runs(text)
    else:
        segments = [(text, False)]
    for segment, chem_sub in segments:
        run = par.add_run(segment)
        font = run.font
        if marks.get("bold"):
            run.bold = True
        if marks.get("italic"):
            run.italic = True
        if marks.get("underline"):
            font.underline = True
        if marks.get("strike"):
            font.strike = True
        if marks.get("color") is not None:
            font.color.rgb = marks["color"]
        if marks.get("highlight"):
            font.highlight_color = WD_COLOR_INDEX.YELLOW
        if marks.get("sup"):
            font.superscript = True
        elif marks.get("sub") or chem_sub:
            font.subscript = True


def _rt_add_hyperlink(par: Any, url: str, text: str) -> None:
    """Hyperlink thật trong docx (relationship + w:hyperlink), xanh gạch chân."""
    if not url:
        par.add_run(text)
        return
    r_id = par.part.relate_to(url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), r_id)
    r = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "0563C1")
    rpr.append(color)
    u = OxmlElement("w:u")
    u.set(qn("w:val"), "single")
    rpr.append(u)
    r.append(rpr)
    t = OxmlElement("w:t")
    t.set(qn("xml:space"), "preserve")
    t.text = text
    r.append(t)
    link.append(r)
    par._p.append(link)  # noqa: SLF001 - python-docx chưa có API hyperlink công khai


def _rt_inline(par: Any, node: Any, marks: dict, chem: bool) -> None:
    """Đệ quy phần INLINE của 1 block: text/mark lồng nhau -> run."""
    from bs4 import NavigableString, Tag

    for child in node.children:
        if isinstance(child, NavigableString):
            if str(child):
                _rt_text_runs(par, str(child), marks, chem)
            continue
        if not isinstance(child, Tag):
            continue
        name = child.name
        if name == "br":
            par.add_run().add_break()
            continue
        if name == "a":
            _rt_add_hyperlink(par, child.get("href", ""), child.get_text(""))
            continue
        m = dict(marks)
        if name in ("strong", "b"):
            m["bold"] = True
        elif name in ("em", "i"):
            m["italic"] = True
        elif name == "u":
            m["underline"] = True
        elif name in ("s", "strike", "del"):
            m["strike"] = True
        elif name == "sub":
            m["sub"] = True
        elif name == "sup":
            m["sup"] = True
        elif name == "mark":
            m["highlight"] = True
        elif name == "span":
            style = child.get("style", "")
            color = _rt_css_color(style, "color")
            if color is not None:
                m["color"] = color
            if _rt_css_color(style, "background-color") is not None:
                m["highlight"] = True
        _rt_inline(par, child, m, chem)


def render_rich(container: Any, html: str, *, first_paragraph: Any = None, chem: bool = True) -> None:
    """Đổ rich text vào Document hoặc ô bảng (_Cell).

    ``first_paragraph``: paragraph có sẵn để dùng cho block đầu (ô bảng có sẵn
    paragraphs[0]; hoặc paragraph nhãn 'a) Mục tiêu: ' để nội dung nối ngay sau nhãn).
    """
    from bs4 import BeautifulSoup, Tag

    soup = BeautifulSoup(html, "html.parser")
    state = {"first": first_paragraph}

    def next_par(style: str | None = None) -> Any:
        """Lấy paragraph kế tiếp: tái dùng ``first`` nếu còn, không thì thêm mới vào container."""
        par = state["first"]
        if par is not None:
            state["first"] = None
            if style:
                try:
                    par.style = style
                except (KeyError, ValueError):  # style thiếu trong template -> giữ Normal
                    pass
            return par
        try:
            return container.add_paragraph(style=style) if style else container.add_paragraph()
        except (KeyError, ValueError):
            return container.add_paragraph()

    def render_list(list_tag: Any, style: str) -> None:
        """Render <ul>/<ol> thành các paragraph list (docx phẳng 1 cấp, list lồng render tiếp sau)."""
        for li in list_tag.find_all("li", recursive=False):
            # Danh sách lồng trong li: tách ra render TIẾP SAU (docx phẳng 1 cấp).
            nested = li.find_all(["ul", "ol"], recursive=False)
            for n in nested:
                n.extract()
            _rt_inline(next_par(style), li, {}, chem)
            for n in nested:
                render_list(n, "List Bullet" if n.name == "ul" else "List Number")

    for child in soup.children:
        if not isinstance(child, Tag):
            text = str(child).strip()
            if text:  # text trần ngoài block (hiếm) -> 1 paragraph thường
                _rt_text_runs(next_par(), text, {}, chem)
            continue
        if child.name == "p":
            _rt_inline(next_par(), child, {}, chem)
        elif child.name in ("ul", "ol"):
            render_list(child, "List Bullet" if child.name == "ul" else "List Number")
        else:  # tag block lạ đã bị sanitize unwrap; phòng hờ vẫn đổ text
            _rt_inline(next_par(), child, {}, chem)


def _heading(doc: Any, text: str, level: int = 1) -> None:
    doc.add_heading(text, level=level)


def _bullets(doc: Any, items: list[Any], chem: bool = False) -> None:
    for it in items:
        p = doc.add_paragraph(style="List Bullet")
        if is_rich(str(it)):
            # Mục tiêu/bullet có định dạng (đậm/nghiêng/x₂…) -> đổ như run Word, không in thẻ thô.
            render_rich(doc, str(it), first_paragraph=p, chem=chem)
        elif chem:
            _add_chem(p, str(it))
        else:
            p.add_run(str(it))


def _labeled(doc: Any, label: str, value: str, chem: bool = True) -> None:
    """Một đoạn dạng '<label>: <value>' với label in đậm."""
    p = doc.add_paragraph()
    p.add_run(f"{label}: ").bold = True
    if is_rich(value):
        # Block đầu của rich text nối ngay sau nhãn, các block sau xuống đoạn mới.
        render_rich(doc, str(value), first_paragraph=p, chem=chem)
    elif chem:
        _add_chem(p, str(value))
    else:
        p.add_run(str(value))


def _fill_cell(cell: Any, text: str) -> None:
    """Đổ text nhiều dòng vào 1 ô bảng, mỗi dòng 1 paragraph, có subscript công thức."""
    if is_rich(text):
        render_rich(cell, str(text), first_paragraph=cell.paragraphs[0])
        return
    lines = str(text).split("\n")
    para = cell.paragraphs[0]
    for i, line in enumerate(lines):
        if i:
            para = cell.add_paragraph()
        _add_chem(para, line)


def _activity_table(doc: Any, to_chuc: str, san_pham: str) -> None:
    """Bảng 2 cột CV 5512: 'Hoạt động của GV và HS' | 'Dự kiến sản phẩm'."""
    table = doc.add_table(rows=2, cols=2)
    table.style = "Table Grid"
    table.autofit = False
    widths = (Inches(3.6), Inches(2.6))
    hdr = table.rows[0].cells
    for cell, text in zip(hdr, ("Hoạt động của giáo viên và học sinh", "Dự kiến sản phẩm")):
        cell.paragraphs[0].add_run(text).bold = True
    body = table.rows[1].cells
    _fill_cell(body[0], to_chuc or "")
    _fill_cell(body[1], san_pham or "")
    for row in table.rows:
        for cell, w in zip(row.cells, widths):
            cell.width = w


# Nhãn tiếng Việt cho khóa JSON học liệu — trùng MV_LABELS bên FE để export/màn hình nhất quán.
_MV_LABELS = {
    "tasks": "Nhiệm vụ",
    "questions": "Câu hỏi",
    "question": "Câu hỏi",
    "answers": "Đáp án",
    "answer": "Đáp án",
    "answer_key": "Đáp án",
    "options": "Lựa chọn",
    "explanation": "Giải thích",
    "instructions": "Hướng dẫn tổ chức",
    "differentiation": "Phân hóa",
    "note": "Lưu ý",
    "before": "Trước khi xem",
    "during": "Khi xem",
    "after": "Sau khi xem",
    "offline_plan": "Phương án khi mất mạng",
    "description": "Mô tả",
    "blanks": "Ô cần điền",
    "situation": "Tình huống",
    "product": "Yêu cầu sản phẩm",
    "checklist": "Tiêu chí đánh giá",
    "guidance": "Gợi ý chấm",
    "criteria": "Tiêu chí",
    "rules": "Luật chơi",
    "content": "Nội dung",
    "setup": "Chuẩn bị",
    "quiz": "Câu hỏi trắc nghiệm",
    "tieu_chi": "Tiêu chí",
    "id": "Số",
    "image_url": "Hình minh họa",
    "image": "Hình minh họa",
    "video_url": "Liên kết video",
    "video_link": "Liên kết video",
    "video": "Liên kết video",
    "huong_dan": "Hướng dẫn",
    "huongdan": "Hướng dẫn",
    "guide": "Hướng dẫn",
    # Định hướng đáp án bản GV (LLM hay sinh key không dấu -> nếu thiếu sẽ hiện "Dinh huong dap an")
    "dinh_huong_dap_an": "Định hướng đáp án",
    "dinh_huong_tra_loi": "Định hướng trả lời",
    "dinh_huong": "Định hướng",
    # Phân hóa (key tiếng Anh do LLM sinh ra)
    "for_struggling_students": "Học sinh cần hỗ trợ",
    "struggling_students": "Học sinh cần hỗ trợ",
    "struggling": "Học sinh cần hỗ trợ",
    "basic": "Học sinh cần hỗ trợ",
    "ho_tro": "Học sinh cần hỗ trợ",
    "for_advanced_students": "Học sinh khá giỏi",
    "advanced_students": "Học sinh khá giỏi",
    "advanced": "Học sinh khá giỏi",
    "mo_rong": "Học sinh khá giỏi",
    "standard": "Học sinh đại trà",
    "dat_yeu_cau": "Học sinh đại trà",
}


def _mv_label(key: Any) -> str:
    k = str(key)
    return _MV_LABELS.get(k, k.replace("_", " ").capitalize())


# Tên môn học hiển thị tiếng Việt (dữ liệu cũ lưu "chemistry").
_SUBJECT_VI = {"chemistry": "Hóa học", "chemical": "Hóa học"}


def _subject_vi(subject: Any) -> str:
    return _SUBJECT_VI.get(str(subject or "").strip().lower(), subject or "Hóa học")


def _dict_item_line(item: dict[str, Any]) -> str:
    """Gộp 1 object trong mảng thành 1 dòng có nhãn tiếng Việt: 'Câu hỏi: … — Lựa chọn: A, B'.

    Giá trị rich text được hạ về text thuần (dòng gộp không giữ được định dạng)."""
    parts = []
    for k, v in item.items():
        val = ", ".join(map(plain, v)) if isinstance(v, list) else plain(v)
        if val not in ("", "None"):
            parts.append(f"{_mv_label(k)}: {val}")
    return " — ".join(parts)


def _render_value(doc: Any, value: Any) -> None:
    """Đổ 1 giá trị (chuỗi/mảng/object) ra docx: mảng -> bullet, object -> đệ quy."""
    if isinstance(value, list):
        for item in value:
            if isinstance(item, dict):
                _add_chem(doc.add_paragraph(style="List Bullet"), _dict_item_line(item))
            elif plain(item).strip():
                _add_chem(doc.add_paragraph(style="List Bullet"), plain(item))
    elif isinstance(value, dict):
        _render_view(doc, value)
    elif is_rich(value):
        render_rich(doc, str(value))
    elif value not in (None, ""):
        _add_chem(doc.add_paragraph(), str(value))


def _add_data_uri_image(doc: Any, value: Any) -> bool:
    """Nhúng ảnh base64 data URI ('data:image/...;base64,...') vào docx. True nếu chèn được."""
    if not isinstance(value, str) or not value.startswith("data:image"):
        return False
    try:
        raw = base64.b64decode(value.split(",", 1)[1])
        doc.add_picture(io.BytesIO(raw), width=Inches(4.5))
        return True
    except Exception:  # noqa: BLE001 - ảnh hỏng không được làm gãy export
        return False


def _render_view(doc: Any, view: Any) -> None:
    """Render 1 view (student_view/teacher_view): mỗi khóa là 1 mục in đậm + nội dung.

    Khóa ảnh (image_url/image): chèn HÌNH; ảnh trống/URL hết hạn -> bỏ qua (không in base64/URL).
    """
    for key, value in (view or {}).items():
        if _add_data_uri_image(doc, value):
            continue
        if key in ("image_url", "image"):
            continue  # không phải data URI nhúng được (rỗng / URL hết hạn) -> bỏ
        # Bỏ mục rỗng để không in 'Nhãn:' trống lủng củng.
        if value in (None, "", [], {}):
            continue
        p = doc.add_paragraph()
        p.add_run(f"{_mv_label(key)}:").bold = True
        _render_value(doc, value)


def _render_generated_materials(doc: Any, draft: dict[str, Any], view_key: str) -> int:
    """Render danh sách học liệu đã sinh theo 1 view (student_view/teacher_view).

    Trả số học liệu đã render (0 nếu không có) -> caller quyết định in tiêu đề mục."""
    materials = draft.get("generated_materials") or []
    for m in materials:
        _heading(doc, f"{m.get('title', '')}", level=2)
        _render_view(doc, m.get(view_key) or {})
    return len(materials)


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


def build_docx(project: dict[str, Any], draft: dict[str, Any], _checklist: list[dict[str, Any]] | None = None) -> bytes:
    """Dựng file .docx giáo án 5512 hoàn chỉnh từ project + draft; trả về bytes để tải về."""
    doc = _new_doc()

    # --- Header CV 5512: Trường / Tổ / Giáo viên (để trống cho GV điền) ---
    head = doc.add_paragraph()
    head.add_run("Trường: ……………………………\tTổ: ……………………………")
    doc.add_paragraph("Họ và tên giáo viên: ……………………………")

    # --- Tên bài dạy + thông tin ---
    title = doc.add_heading(f"TÊN BÀI DẠY: {project.get('title', '')}", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    info = doc.add_paragraph()
    info.add_run(
        f"Môn học/Hoạt động giáo dục: {_subject_vi(project.get('subject'))}; "
        f"Lớp: {project.get('grade_level', '')}\n"
        f"Thời gian thực hiện: {_periods(project)} tiết"
    )

    if draft.get("lesson_overview"):
        if is_rich(draft["lesson_overview"]):
            render_rich(doc, draft["lesson_overview"])
        else:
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
    # Đúng chuẩn CV 5512: mục II CHỈ liệt kê thiết bị dạy học & học liệu.
    # key_concepts / chemical_equations / safety_notes vẫn nằm trong draft để phục vụ
    # RAG query, ép an toàn (safety_gate) và checklist — chỉ KHÔNG in vào document nữa.
    _heading(doc, "II. THIẾT BỊ DẠY HỌC VÀ HỌC LIỆU")
    if draft.get("materials"):
        _bullets(doc, draft["materials"], chem=True)

    # --- III. TIẾN TRÌNH DẠY HỌC ---
    # Mỗi hoạt động: Mục tiêu (a) + Nội dung (b) dạng đoạn; Tổ chức thực hiện (d) + Sản
    # phẩm (c) gộp thành BẢNG 2 cột "Hoạt động GV–HS | Dự kiến sản phẩm" theo format 5512.
    _heading(doc, "III. TIẾN TRÌNH DẠY HỌC")
    # Map hoạt động -> số phụ lục học liệu (để c) Sản phẩm dẫn chiếu "đáp án/sản phẩm mẫu ở Phụ lục N").
    _phu_luc_by_phase: dict[str, list[str]] = {}
    for _m in draft.get("generated_materials") or []:
        if _m.get("approved") and _m.get("appendix_no"):
            _phu_luc_by_phase.setdefault(_m.get("phase_id", ""), []).append(f"Phụ lục {_m['appendix_no']}")
    for idx, step in enumerate(draft.get("procedure", []) or [], start=1):
        phase = str(step.get("phase", "")) or f"Hoạt động {idx}"
        mins = step.get("duration_minutes", "")
        doc.add_paragraph(f"{phase} ({mins} phút)" if mins != "" else phase, style="Heading 3")
        if step.get("muc_tieu"):
            _labeled(doc, "a) Mục tiêu", step["muc_tieu"])
        if step.get("noi_dung"):
            _labeled(doc, "b) Nội dung", step["noi_dung"])

        # c) Sản phẩm: TÁCH RIÊNG 1 dòng (CV 5512); dẫn chiếu phụ lục chứa đáp án/sản phẩm mẫu.
        _refs = _phu_luc_by_phase.get(step.get("phase_id", ""), [])
        if step.get("san_pham") or _refs:
            sp = step.get("san_pham") or ""
            if _refs:
                sp = (sp + " " if sp else "") + f"(đáp án/sản phẩm mẫu: {', '.join(_refs)})"
            _labeled(doc, "c) Sản phẩm", sp)
        # d) Tổ chức thực hiện: bảng 2 cột "HĐ của GV và HS | Dự kiến sản phẩm"; cột trái chứa
        # 4 bước + học liệu dẫn chiếu "(Phụ lục N)" (nội dung đầy đủ ở Phụ lục).
        to_chuc = step.get("to_chuc_thuc_hien")
        san_pham = step.get("san_pham")
        if to_chuc or san_pham:
            doc.add_paragraph("d) Tổ chức thực hiện:").runs[0].bold = True
            _activity_table(doc, to_chuc or "", san_pham or "")
        # Phiếu học tập của hoạt động (legacy inline; luồng flow dẫn
        # chiếu qua "Tổ chức thực hiện" + nội dung ở phụ lục).
        if step.get("phieu_hoc_tap"):
            doc.add_paragraph("Phiếu học tập:").runs[0].bold = True
            _bullets(doc, step["phieu_hoc_tap"], chem=True)
        # Phân cấp 3 mức bài tập (hoạt động Luyện tập): chỉ in nếu có nội dung.
        pc = step.get("phan_cap") or {}
        if any(pc.get(k) for k in ("ho_tro", "dat_yeu_cau", "mo_rong")):
            doc.add_paragraph("Phân hóa bài tập:").runs[0].bold = True
            for key, label in (
                ("ho_tro", "Mức hỗ trợ"),
                ("dat_yeu_cau", "Mức đạt yêu cầu"),
                ("mo_rong", "Mức mở rộng/thử thách"),
            ):
                if pc.get(key):
                    _labeled(doc, label, pc[key], chem=True)
        # Tương thích ngược draft shape cũ (teacher/student) — không có bảng thì xếp đoạn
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
    # Phiếu học tập KHÔNG còn ở đây — đã render trong từng hoạt động ở mục III (hướng A).
    has_appendix = any(draft.get(k) for k in ("quiz", "answer_key", "slide_outline", "homework"))
    if has_appendix:
        _heading(doc, "PHỤ LỤC — HỌC LIỆU & ĐÁNH GIÁ")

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
            if is_rich(draft["homework"]):
                render_rich(doc, draft["homework"])
            else:
                _add_chem(doc.add_paragraph(), draft["homework"])

    # --- PHỤ LỤC — HỌC LIỆU (chuẩn CV 5512): nội dung ĐẦY ĐỦ + ảnh, đánh số khớp dẫn chiếu
    # ở mục II/III. Ưu tiên học liệu đã duyệt (có appendix_no); chưa sync -> đánh số tạm.
    _gen_mats = draft.get("generated_materials") or []
    _appendix_mats = [m for m in _gen_mats if m.get("approved")] or _gen_mats
    _appendix_mats = sorted(_appendix_mats, key=lambda m: m.get("appendix_no") or 0)
    if _appendix_mats:
        _heading(doc, "PHỤ LỤC — HỌC LIỆU")
        for i, m in enumerate(_appendix_mats, start=1):
            no = m.get("appendix_no") or i
            _heading(doc, f"Phụ lục {no} — {m.get('title', '')}", level=2)
            if m.get("student_view"):
                doc.add_paragraph("Bản học sinh:").runs[0].bold = True
                _render_view(doc, m["student_view"])
            if m.get("teacher_view"):
                doc.add_paragraph("Bản giáo viên:").runs[0].bold = True
                _render_view(doc, m["teacher_view"])

    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def _materials_docx(project: dict[str, Any], draft: dict[str, Any], view_key: str, title: str) -> bytes:
    """Docx tách riêng: chỉ 1 view (bản HS / bản GV) của các học liệu đã sinh + phiếu mục III."""
    doc = _new_doc()
    head = doc.add_heading(f"{title} — {project.get('title', '')}", level=0)
    head.alignment = WD_ALIGN_PARAGRAPH.CENTER

    count = _render_generated_materials(doc, draft, view_key)
    # Bản học sinh kèm theo phiếu học tập gắn trong tiến trình (mục III).
    if view_key == "student_view":
        for idx, step in enumerate(draft.get("procedure", []) or [], start=1):
            if step.get("phieu_hoc_tap"):
                _heading(doc, f"Phiếu — {step.get('phase', '') or f'Hoạt động {idx}'}", level=2)
                _bullets(doc, step["phieu_hoc_tap"], chem=True)
                count += 1
    if count == 0:
        doc.add_paragraph("(Chưa có học liệu nào được sinh.)")

    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def build_student_docx(project: dict[str, Any], draft: dict[str, Any]) -> bytes:
    """Bản học sinh: nội dung học liệu HS dùng (không đáp án) + phiếu học tập."""
    return _materials_docx(project, draft, "student_view", "HỌC LIỆU — BẢN HỌC SINH")


def build_teacher_docx(project: dict[str, Any], draft: dict[str, Any]) -> bytes:
    """Bản giáo viên: đáp án, hướng dẫn tổ chức, bảng kiểm của các học liệu."""
    return _materials_docx(project, draft, "teacher_view", "HỌC LIỆU — BẢN GIÁO VIÊN")
