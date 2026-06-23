from src.rag.chunking import (
    _collapse_html_tables,
    chunk_documents,
    classify_content_type,
    clean_ocr_text,
)

# Bảng HTML kiểu prebuilt-layout (xem bai7_ocr.md): mỗi tag 1 dòng.
_TABLE_OCR = (
    "<table>\n"
    "<tr>\n<th>Nhóm</th>\n<th>IA</th>\n<th>IIA</th>\n</tr>\n"
    "<tr>\n<td>Li</td>\n<td>Be</td>\n<td>B</td>\n</tr>\n"
    "<tr>\n<td>0,98</td>\n<td>1,57</td>\n<td>2,04</td>\n</tr>\n"
    "</table>"
)


def test_clean_ocr_text_removes_ads_and_noise():
    raw = (
        "# Bài 1\n"
        "Nội dung học thật.\n"
        "<figure>\n"
        "<!-- PageBreak -->\n"
        "=> Giáo viên có thể xem giáo án word hóa học 10 cánh diều\n"
        "Nguồn: Kenhgiaovien.com – Zalo Fidutech: 0386 168 725\n"
        "[Trang 3: không trích được — cần nhập tay]\n"
        "Tiếp tục nội dung.\n"
    )
    out = clean_ocr_text(raw)
    assert "Nội dung học thật." in out
    assert "Tiếp tục nội dung." in out
    assert "kenhgiaovien" not in out.lower()
    assert "<figure>" not in out
    assert "PageBreak" not in out
    assert "không trích được" not in out


def test_chunk_documents_splits_markdown_headings():
    chunks = chunk_documents(
        [
            {
                "id": 1,
                "filename": "sgk.md",
                "content": "# Axit\nAxit lam quy tim hoa do.\n\n# Bazo\nBazo lam quy tim hoa xanh.",
            }
        ]
    )

    assert len(chunks) == 2
    assert chunks[0].heading == "Axit"
    assert chunks[0].id


def test_classify_content_type_by_heading():
    assert classify_content_type("Bài tập", "Bài 1...") == "exercise"
    assert classify_content_type("Mục tiêu", "...") == "objectives"
    assert classify_content_type("Em có biết", "...") == "enrichment"
    assert classify_content_type("Hình 4.1. Sơ đồ", "") == "figure_caption"
    # Không khớp luật nào -> mặc định core_knowledge
    assert classify_content_type("Axit", "Axit làm quỳ tím hóa đỏ.") == "core_knowledge"


def test_classify_exercise_by_bai_items():
    # "Bài 1." trong text -> trang bài tập, dù heading không chứa "bài tập"
    assert classify_content_type("", "Bài 1. Tính số mol...\n\nBài 2. Cho biết...") == "exercise"
    assert classify_content_type("Học xong bài học này", "...") == "objectives"


def test_chunk_filters_markdown_noise():
    content = (
        "# Bài 2\n\n<!-- PageHeader=\"CHỦ ĐỀ 1\" -->\n\n<figure>\n</figure>\n\n"
        "## 8\n\nNội dung thật của bài học nằm ở đây.\n\n"
        "<figcaption>Hình 2.1. Sơ đồ nguyên tử</figcaption>"
    )
    chunks = chunk_documents([{"id": 1, "filename": "x.md", "content": content}])
    blob = "\n".join(c.text for c in chunks)
    assert "<figure>" not in blob and "PageHeader" not in blob
    # heading rác "## 8" bị bỏ, không thành heading của chunk nào
    assert all(c.heading != "8" for c in chunks)
    # text trong figcaption được giữ lại
    assert "Hình 2.1. Sơ đồ nguyên tử" in blob


def test_chunk_merges_small_paragraphs_under_max_chars():
    # 5 đoạn ngắn cùng 1 mục -> gộp lại, KHÔNG thành 5 chunk vụn
    paras = "\n\n".join(f"Đoạn số {i} có một ít nội dung." for i in range(5))
    content = f"# Mục A\n\n{paras}"
    chunks = chunk_documents(
        [{"id": 1, "filename": "x.md", "content": content}], max_chars=800, overlap=0
    )
    assert len(chunks) == 1
    assert "Đoạn số 0" in chunks[0].text and "Đoạn số 4" in chunks[0].text


def test_chunk_splits_when_exceeding_max_chars():
    # Đoạn lớn hơn max_chars nhỏ -> tách thành nhiều chunk
    paras = "\n\n".join(f"Đoạn {i} " + "x" * 50 for i in range(6))
    content = f"# Mục A\n\n{paras}"
    chunks = chunk_documents(
        [{"id": 1, "filename": "x.md", "content": content}], max_chars=120, overlap=0
    )
    assert len(chunks) > 1


def test_collapse_html_tables_keeps_data_drops_tags():
    out = _collapse_html_tables(_TABLE_OCR)
    # tag bảng biến mất
    assert "<td>" not in out and "<tr>" not in out and "<table>" not in out
    # dữ liệu ô được giữ, ô nối bằng " | "
    assert "Nhóm | IA | IIA" in out
    assert "Li | Be | B" in out
    assert "0,98 | 1,57 | 2,04" in out


def test_chunk_documents_collapses_table_into_single_chunk():
    content = f"# Độ âm điện\n\nBảng độ âm điện theo nhóm:\n\n{_TABLE_OCR}"
    chunks = chunk_documents([{"id": 1, "filename": "bai7.md", "content": content}])
    blob = "\n".join(c.text for c in chunks)
    # không còn rác tag trong vector store
    assert "<td>" not in blob and "<tr>" not in blob and "<table>" not in blob
    # dữ liệu bảng còn nguyên, gom về 1 chunk (bảng nhỏ + cùng mục)
    assert "Li | Be | B" in blob
    assert len(chunks) == 1


def test_clean_ocr_text_collapses_tables():
    out = clean_ocr_text(f"# T\n\n{_TABLE_OCR}")
    assert "<td>" not in out and "<table>" not in out
    assert "Li | Be | B" in out


def test_chunk_filters_stray_table_tags_when_malformed():
    # bảng méo (thiếu </table>) -> regex block không khớp -> tag lẻ phải bị lọc fallback
    content = "# Mục A\n\nNội dung.\n\n<table>\n<tr>\n<td>X</td>\n<td>Y</td>\n"
    chunks = chunk_documents([{"id": 1, "filename": "x.md", "content": content}])
    blob = "\n".join(c.text for c in chunks)
    # tag bảng lẻ bị lọc, ô có nội dung được gỡ tag -> còn text trần
    assert "<table>" not in blob and "<tr>" not in blob and "<td>" not in blob
    assert "Nội dung." in blob
    assert "X" in blob and "Y" in blob


def test_chunk_strips_ocr_ballot_garbage():
    # ☒ = ô OCR render hỏng (Bài 7); dòng chỉ toàn ☒ bị bỏ, ☒ lẫn trong câu bị gỡ
    content = "# Mục A\n\nBán kính giảm dần ☒ ☒ rồi tăng.\n\n☒\n\nTiếp tục nội dung."
    chunks = chunk_documents([{"id": 1, "filename": "x.md", "content": content}])
    blob = "\n".join(c.text for c in chunks)
    assert "☒" not in blob
    assert "Bán kính giảm dần" in blob and "Tiếp tục nội dung" in blob


def test_chunk_detects_standalone_warmup_question():
    # Warm-up SGK = câu hỏi mở đầu (không heading riêng) TRƯỚC mục đánh số 1 -> gắn warmup.
    content = (
        "# Bài 5 Chất\n\nQuan sát Hình 5.1, hãy cho biết tên các hạt?\n\n"
        "# 1. Khái niệm\n\nChất là vật chất tạo nên vật thể."
    )
    chunks = chunk_documents([{"id": 1, "filename": "x.md", "content": content}])
    warmups = [c for c in chunks if c.metadata["content_type"] == "warmup"]
    assert len(warmups) == 1
    assert "hãy cho biết" in warmups[0].text.lower()


def test_question_after_numbered_section_is_not_warmup():
    # Câu hỏi NẰM SAU mục đánh số -> đã hết vùng mở đầu -> KHÔNG phải warmup.
    content = "# 1. Khái niệm\n\nChất là vật chất.\n\nEm hãy cho một ví dụ?"
    chunks = chunk_documents([{"id": 1, "filename": "x.md", "content": content}])
    assert all(c.metadata["content_type"] != "warmup" for c in chunks)


def test_chunk_documents_attaches_content_type():
    chunks = chunk_documents(
        [
            {
                "id": 1,
                "filename": "sgk.md",
                "content": "# Mục tiêu\nHieu ve axit.\n\n# Bài tập\nBai 1...",
                "metadata": {"source_path": "sgk.md"},
            }
        ]
    )

    assert chunks[0].metadata["content_type"] == "objectives"
    assert chunks[1].metadata["content_type"] == "exercise"
    # metadata sẵn có của document được giữ lại
    assert chunks[0].metadata["source_path"] == "sgk.md"

