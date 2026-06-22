from src.rag.chunking import chunk_documents, classify_content_type, clean_ocr_text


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

