"""Test retrieval.ingest_project: nạp chủ động qua ensure_ingested + đếm chunk."""
from src.services import retrieval


def test_ingest_project_calls_ensure_ingested_and_counts(monkeypatch):
    calls = {}

    def fake_ensure(documents, *, project_id):
        calls["docs"] = documents
        calls["pid"] = project_id

    monkeypatch.setattr(retrieval.rag_retriever, "ensure_ingested", fake_ensure)
    monkeypatch.setattr(
        retrieval.rag_vector_store, "existing_chunk_ids", lambda pid: {"a", "b", "c"}
    )

    out = retrieval.ingest_project(
        [{"id": 1, "project_id": 7, "filename": "x.md", "content": "x"}], project_id=7
    )
    assert out == {"chunk_count": 3}
    # truyền TOÀN BỘ tài liệu + đúng project_id (để dọn-thừa tính đúng)
    assert calls["pid"] == 7 and len(calls["docs"]) == 1
