def test_rag_package_imports_without_optional_dependencies():
    import src.rag.retriever  # noqa: F401


def test_retrieve_sources_queries_each_bucket_by_project(monkeypatch):
    # retrieve_sources chỉ ĐỌC kho: mỗi bucket 1 query, khóa theo project_id, KHÔNG embed
    # lại tài liệu (không gọi chunk/upsert).
    from src.rag import retriever
    from src.rag.schemas import SearchResult

    calls = []

    def fake_query_chunks(query, *, top_k, project_id, content_types):
        calls.append({"project_id": project_id, "top_k": top_k})
        # mỗi bucket trả 1 hit riêng để kiểm dedup + gộp
        cid = "|".join(sorted(content_types))
        return [SearchResult(text=cid, score=0.9, chunk_id=cid, metadata={"content_type": cid})]

    monkeypatch.setattr(retriever, "query_chunks", fake_query_chunks)

    sources = retriever.retrieve_sources({"title": "Axit-bazơ"}, project_id=7, top_k=3)

    assert len(calls) == len(retriever._BUCKETS)  # mỗi bucket 1 query
    assert all(c["project_id"] == 7 for c in calls)  # luôn khóa project
    assert all(c["top_k"] == 3 for c in calls)  # truyền đúng top_k
    assert len(sources) == len(retriever._BUCKETS)  # 4 bucket -> 4 hit phân biệt


def test_retrieve_sources_empty_query_returns_empty(monkeypatch):
    from src.rag import retriever

    monkeypatch.setattr(
        retriever, "query_chunks", lambda *a, **k: (_ for _ in ()).throw(AssertionError("không nên query"))
    )
    assert retriever.retrieve_sources({}, project_id=7) == []


def test_vector_store_builds_metadata_filter():
    from src.rag.vector_store import _build_where

    assert _build_where(project_id=7) == {"project_id": 7}
    assert _build_where(content_types=["b", "a"]) == {"content_type": {"$in": ["a", "b"]}}
    assert _build_where(project_id=7, content_types=["x"]) == {
        "$and": [{"project_id": 7}, {"content_type": {"$in": ["x"]}}]
    }
