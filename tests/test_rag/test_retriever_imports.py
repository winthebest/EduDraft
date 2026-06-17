def test_rag_package_imports_without_optional_dependencies():
    import src.rag.retriever  # noqa: F401


def test_retrieve_from_chunks_queries_only_current_scope(monkeypatch):
    from src.rag import retriever

    calls = {}

    def fake_upsert_chunks(chunks, *, scope_id):
        calls["upsert_scope_id"] = scope_id
        calls["chunk_ids"] = {chunk.id for chunk in chunks}

    def fake_query_chunks(query, *, top_k, scope_id, allowed_ids):
        calls["query"] = query
        calls["top_k"] = top_k
        calls["query_scope_id"] = scope_id
        calls["allowed_ids"] = allowed_ids
        return []

    monkeypatch.setattr(retriever, "upsert_chunks", fake_upsert_chunks)
    monkeypatch.setattr(retriever, "query_chunks", fake_query_chunks)

    retriever.retrieve_from_chunks(
        [
            {"doc_id": 1, "filename": "a.md", "heading": "A", "chunk_index": 0, "text": "alpha"},
            {"doc_id": 1, "filename": "a.md", "heading": "B", "chunk_index": 1, "text": "beta"},
        ],
        "alpha",
        top_k=1,
    )

    assert calls["upsert_scope_id"]
    assert calls["query_scope_id"] == calls["upsert_scope_id"]
    assert calls["allowed_ids"] == calls["chunk_ids"]
    assert calls["top_k"] == 1


def test_vector_store_builds_metadata_filter():
    from src.rag.vector_store import _build_where

    assert _build_where(scope_id="abc", allowed_ids=None) == {"scope_id": "abc"}
    assert _build_where(scope_id=None, allowed_ids={"b", "a"}) == {
        "chunk_id": {"$in": ["a", "b"]}
    }
    assert _build_where(scope_id="abc", allowed_ids={"b", "a"}) == {
        "$and": [{"scope_id": "abc"}, {"chunk_id": {"$in": ["a", "b"]}}]
    }
