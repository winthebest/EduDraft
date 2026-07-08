"""Unit test cho services: chem subscript, retrieval, checklist, export."""
from pathlib import Path

from src.services import retrieval
from src.services.checklist import run_checklist, total_duration
from src.services.chem import formula_runs, to_unicode_subscript
from src.services.export_docx import build_docx
from src.services.mock_data import mock_core, mock_materials, mock_quiz


# ---- chem ----
def test_unicode_subscript_keeps_coefficient():
    # Hệ số đầu (2) giữ nguyên, chỉ số sau chữ cái thành subscript
    assert to_unicode_subscript("2NaOH") == "2NaOH"
    assert to_unicode_subscript("H2SO4") == "H₂SO₄"
    assert to_unicode_subscript("Cu(OH)2") == "Cu(OH)₂"


def test_formula_runs_marks_subscript():
    runs = formula_runs("H2O")
    # 'H' normal, '2' subscript, 'O' normal
    assert ("2", True) in runs
    assert any(seg == "H" and not sub for seg, sub in runs)


# ---- retrieval ----
def test_chunk_documents_splits_by_heading():
    docs = [
        {"id": 1, "filename": "a.md", "content": "# Axit\nAxit làm quỳ tím hóa đỏ.\n\n# Bazơ\nBazơ làm quỳ tím hóa xanh."}
    ]
    chunks = retrieval.chunk_documents(docs)
    assert len(chunks) == 2


def test_retrieve_documents_ingests_once_then_queries(monkeypatch):
    # Adapter: derive project_id -> ensure_ingested -> retrieve_sources(project_id).
    calls = {}

    def fake_ensure_ingested(documents, *, project_id):
        calls["ingest_project"] = project_id

    def fake_retrieve_sources(context, *, project_id, top_k):
        calls["retrieve_project"] = project_id
        calls["top_k"] = top_k
        return [{"filename": "a.md", "text": "x", "content_type": "example"}]

    monkeypatch.setattr(retrieval.rag_retriever, "ensure_ingested", fake_ensure_ingested)
    monkeypatch.setattr(retrieval.rag_retriever, "retrieve_sources", fake_retrieve_sources)

    docs = [{"id": 1, "project_id": 7, "filename": "a.md", "content": "# Axit\n..."}]
    hits = retrieval.retrieve_documents(docs, {"title": "Axit"}, top_k=3)

    assert calls == {"ingest_project": 7, "retrieve_project": 7, "top_k": 3}
    assert hits[0]["content_type"] == "example"


def test_retrieve_documents_no_project_id_returns_empty():
    # Tài liệu thiếu project_id -> không filter được kho -> trả rỗng (không query toàn kho).
    assert retrieval.retrieve_documents([{"id": 1, "content": "x"}], {"title": "Axit"}) == []


def test_purge_project_delegates_to_vector_store(monkeypatch):
    seen = {}
    monkeypatch.setattr(
        retrieval.rag_vector_store, "delete_project_chunks", lambda pid: seen.setdefault("pid", pid)
    )
    retrieval.purge_project(9)
    assert seen["pid"] == 9


def test_purge_project_swallows_errors(monkeypatch):
    # Store lỗi/thiếu deps KHÔNG được làm gãy việc xóa project.
    def boom(pid):
        raise RuntimeError("chromadb chưa cài")

    monkeypatch.setattr(retrieval.rag_vector_store, "delete_project_chunks", boom)
    retrieval.purge_project(9)  # không ném


def test_load_source_documents_reads_markdown_files(tmp_path):
    source_dir = tmp_path / "sources"
    source_dir.mkdir()
    (source_dir / "b.md").write_text("# B\nNoi dung B", encoding="utf-8")
    (source_dir / "a.md").write_text("# A\nNoi dung A", encoding="utf-8")
    (source_dir / "skip.txt").write_text("ignore", encoding="utf-8")

    docs = retrieval.load_source_documents(source_dir, project_id=7)

    assert [d["filename"] for d in docs] == ["a.md", "b.md"]
    assert docs[0]["project_id"] == 7
    assert docs[0]["content"].startswith("# A")


def test_load_sample_sources_as_documents():
    root = Path(__file__).resolve().parents[2]
    source_dir = root / "tests" / "fixtures" / "sample_data" / "projects" / "bai_phan_ung_hoa_hoc" / "sources"

    docs = retrieval.load_source_documents(source_dir)

    assert len(docs) >= 2
    assert all(d["filename"].endswith(".md") for d in docs)
    assert all(d["content"].lstrip().startswith("#") for d in docs)


# ---- checklist ----
def _full_draft():
    ctx = {"lesson_type": "thuc_hanh", "unit_topic": "Axit", "duration_minutes": 45}
    core = mock_core(ctx)
    draft = {**core, **mock_materials(ctx, core), **mock_quiz(ctx, core)}
    return draft, ctx


def test_checklist_13_items_and_duration():
    draft, ctx = _full_draft()
    items = run_checklist(draft, ctx)
    assert len(items) == 13
    assert total_duration(draft) == 45
    duration_item = next(i for i in items if i["key"] == "duration")
    assert duration_item["status"] == "pass"


def test_checklist_warmup_recognizes_mo_dau():
    # Phase "Xác định vấn đề / Mở đầu" (chuẩn CV5512) phải được nhận là warm-up -> pass.
    draft, ctx = _full_draft()
    items = run_checklist(draft, ctx)
    warmup = next(i for i in items if i["key"] == "warmup")
    assert warmup["status"] == "pass"


def test_checklist_flags_missing_safety_for_experiment():
    draft, ctx = _full_draft()
    draft["safety_notes"] = []  # bài thí nghiệm mà thiếu an toàn
    items = run_checklist(draft, ctx)
    safety = next(i for i in items if i["key"] == "safety")
    assert safety["status"] == "fail"


# ---- mục II: thiết bị/học liệu do AI đề xuất (giáo viên sửa) ----
def test_generate_draft_includes_ai_materials():
    from src.agents.graph import run_generator

    ctx = {
        "title": "Bài Axit",
        "unit_topic": "Axit",
        "duration_minutes": 45,
        "available_materials": ["Quỳ tím"],
    }
    result = run_generator(ctx)
    mats = result["draft"]["materials"]
    # Mục II do AI/mock đề xuất -> là list không rỗng (không còn nhập cứng từ user).
    assert isinstance(mats, list) and mats


# ---- export ----
def test_build_docx_returns_bytes():
    draft, ctx = _full_draft()
    items = run_checklist(draft, ctx)
    data = build_docx({"title": "Bài Axit", "grade_level": 9}, draft, items)
    assert isinstance(data, bytes)
    assert data[:2] == b"PK"  # DOCX là file zip


def test_build_docx_procedure_uses_two_column_table():
    """III. Tiến trình render mỗi hoạt động thành bảng 'GV-HS | Dự kiến sản phẩm'."""
    import io

    from docx import Document

    draft, ctx = _full_draft()
    data = build_docx({"title": "X", "grade_level": 9}, draft, [])
    doc = Document(io.BytesIO(data))
    headers = [cell.text for tbl in doc.tables for cell in tbl.rows[0].cells]
    assert "Dự kiến sản phẩm" in headers
    assert "Hoạt động của giáo viên và học sinh" in headers


def test_merge_node_clears_warmup_phieu():
    """HĐ Khởi động/Mở đầu KHÔNG có phiếu — merge_node xóa nếu LLM lỡ sinh."""
    from src.agents.nodes.lesson_nodes import merge_node

    state = {
        "context": {},
        "core": {
            "procedure": [
                {"phase": "Hoạt động 1: Khởi động", "phieu_hoc_tap": ["X"]},
                {"phase": "Hoạt động 2: Hình thành kiến thức", "phieu_hoc_tap": ["Y"]},
            ]
        },
        "materials": {},
        "quiz": {},
    }
    proc = merge_node(state)["draft"]["procedure"]
    assert proc[0]["phieu_hoc_tap"] == []  # warmup -> xóa
    assert proc[1]["phieu_hoc_tap"] == ["Y"]  # giữ


def test_phieu_hoc_tap_renders_in_section_iii():
    """Hướng A: phiếu học tập nằm TRONG hoạt động III, không ở Phụ lục."""
    import io

    from docx import Document

    draft, ctx = _full_draft()
    assert any(s.get("phieu_hoc_tap") for s in draft["procedure"])  # mock gắn phiếu cho HĐ
    assert "worksheet" not in draft  # Call 2 (mock_materials) không còn sinh worksheet
    data = build_docx({"title": "X", "grade_level": 9}, draft, [])
    doc = Document(io.BytesIO(data))
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "Phiếu học tập:" in text  # render kèm hoạt động trong III


def test_section_ii_only_has_materials():
    """Mục II chỉ liệt kê thiết bị/học liệu — không in kiến thức/phương trình/an toàn."""
    import io

    from docx import Document

    draft, ctx = _full_draft()
    data = build_docx({"title": "X", "grade_level": 9}, draft, [])
    doc = Document(io.BytesIO(data))
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "Kiến thức trọng tâm:" not in text
    assert "Phương trình / công thức liên quan:" not in text
    assert "Lưu ý an toàn:" not in text
