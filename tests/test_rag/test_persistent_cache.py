"""Mức 1 — persistent cache: ensure_ingested embed MỘT LẦN, dedup, dọn chunk thừa.

Test thuần (không cần ChromaDB/Voyage): monkeypatch các hàm vector_store trong retriever.
"""
from src.rag import retriever

_DOC = {
    "id": 1,
    "project_id": 7,
    "filename": "sgk.md",
    "content": "# Mục tiêu\nHọc xong bài.\n\n# Kiến thức\nAxit làm quỳ tím hóa đỏ.",
}


def _patch_store(monkeypatch, existing_ids):
    """Giả lập store: existing_ids là tập chunk_id đang có. Ghi lại upsert/delete."""
    state = {"existing": set(existing_ids), "upserted": [], "deleted": []}

    monkeypatch.setattr(retriever, "existing_chunk_ids", lambda pid: set(state["existing"]))
    monkeypatch.setattr(
        retriever, "upsert_chunks", lambda chunks: state["upserted"].append([c.id for c in chunks])
    )
    monkeypatch.setattr(
        retriever, "delete_chunks", lambda ids: state["deleted"].append(set(ids))
    )
    return state


def _chunk_ids():
    from src.config import get_settings
    from src.rag.chunking import chunk_documents

    s = get_settings()
    return {
        c.id
        for c in chunk_documents([_DOC], max_chars=s.rag_chunk_size, overlap=s.rag_chunk_overlap)
    }


def test_first_ingest_embeds_all(monkeypatch):
    # Bài mới: store rỗng -> embed toàn bộ chunk, không xóa gì.
    state = _patch_store(monkeypatch, existing_ids=set())
    retriever.ensure_ingested([_DOC], project_id=7)
    assert len(state["upserted"]) == 1  # 1 lần upsert
    assert set(state["upserted"][0]) == _chunk_ids()
    assert state["deleted"] == []


def test_second_ingest_skips_when_already_present(monkeypatch):
    # Generate lần 2 (cùng nội dung): store đã có đủ chunk -> KHÔNG embed lại, KHÔNG xóa.
    state = _patch_store(monkeypatch, existing_ids=_chunk_ids())
    retriever.ensure_ingested([_DOC], project_id=7)
    assert state["upserted"] == []  # không embed lại -> hết lãng phí
    assert state["deleted"] == []


def test_edited_content_cleans_stale_chunks(monkeypatch):
    # Store có id "cũ" không còn trong chunk mới -> dọn; chunk mới -> embed.
    state = _patch_store(monkeypatch, existing_ids={"stale-old-id"})
    retriever.ensure_ingested([_DOC], project_id=7)
    assert state["deleted"] == [{"stale-old-id"}]  # dọn chunk thừa
    assert set(state["upserted"][0]) == _chunk_ids()  # embed chunk mới
