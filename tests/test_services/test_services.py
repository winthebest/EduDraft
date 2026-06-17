"""Unit test cho services: chem subscript, retrieval, checklist, export."""
from pathlib import Path

from src.rag.schemas import SearchResult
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
def test_chunk_and_retrieve(monkeypatch):
    docs = [
        {"id": 1, "filename": "a.md", "content": "# Axit\nAxit làm quỳ tím hóa đỏ.\n\n# Bazơ\nBazơ làm quỳ tím hóa xanh."}
    ]
    chunks = retrieval.chunk_documents(docs)
    assert len(chunks) == 2

    def fake_retrieve_from_chunks(chunks, query, *, top_k):
        assert top_k == 1
        assert "axit" in query.lower()
        return [
            SearchResult(
                text=chunks[0]["text"],
                score=0.9,
                doc_id=chunks[0]["doc_id"],
                filename=chunks[0]["filename"],
                heading=chunks[0]["heading"],
            )
        ]

    monkeypatch.setattr(retrieval.rag_retriever, "retrieve_from_chunks", fake_retrieve_from_chunks)
    hits = retrieval.retrieve(chunks, "axit quỳ tím", top_k=1)
    assert len(hits) == 1
    assert "xit" in hits[0]["text"].lower() or "axit" in hits[0]["heading"].lower()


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
    source_dir = root / "sample_data" / "projects" / "bai_phan_ung_hoa_hoc" / "sources"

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


def test_checklist_flags_missing_safety_for_experiment():
    draft, ctx = _full_draft()
    draft["safety_notes"] = []  # bài thí nghiệm mà thiếu an toàn
    items = run_checklist(draft, ctx)
    safety = next(i for i in items if i["key"] == "safety")
    assert safety["status"] == "fail"


# ---- export ----
def test_build_docx_returns_bytes():
    draft, ctx = _full_draft()
    items = run_checklist(draft, ctx)
    data = build_docx({"title": "Bài Axit", "grade_level": 9}, draft, items)
    assert isinstance(data, bytes)
    assert data[:2] == b"PK"  # DOCX là file zip
