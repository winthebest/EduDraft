def test_rag_package_imports_without_optional_dependencies():
    import src.rag.retriever  # noqa: F401


def test_retrieve_sources_queries_each_bucket_by_project(monkeypatch):
    # retrieve_sources chỉ ĐỌC kho: mỗi bucket 1 query, khóa theo project_id, KHÔNG embed
    # lại tài liệu (không gọi chunk/upsert). Embed 4 query bucket GỘP 1 call.
    from src.rag import retriever
    from src.rag.schemas import SearchResult

    embed_calls = []

    def fake_embed_queries(queries):
        embed_calls.append(list(queries))  # ghi lại để kiểm "gộp 1 call, 4 câu"
        return [[float(i)] for i in range(len(queries))]

    calls = []

    def fake_query_chunks(query, *, top_k, project_id, content_types, query_embedding):
        calls.append({"project_id": project_id, "top_k": top_k, "emb": query_embedding})
        cid = "|".join(sorted(content_types))
        return [SearchResult(text=cid, score=0.9, chunk_id=cid, metadata={"content_type": cid})]

    monkeypatch.setattr(retriever, "embed_queries", fake_embed_queries)
    monkeypatch.setattr(retriever, "query_chunks", fake_query_chunks)

    sources = retriever.retrieve_sources({"title": "Axit-bazơ"}, project_id=7, top_k=3)

    n = len(retriever._BUCKETS)
    assert len(embed_calls) == 1  # GỘP: chỉ 1 call embed cho cả 4 bucket
    assert len(embed_calls[0]) == n  # đúng 4 câu query
    assert len(calls) == n  # mỗi bucket vẫn query Chroma 1 lần
    assert all(c["project_id"] == 7 and c["top_k"] == 3 for c in calls)
    assert [c["emb"] for c in calls] == [[0.0], [1.0], [2.0], [3.0]]  # đúng vector từng bucket
    assert len(sources) == n  # 4 bucket -> 4 hit phân biệt


def test_retrieve_sources_empty_query_returns_empty(monkeypatch):
    from src.rag import retriever

    monkeypatch.setattr(
        retriever, "query_chunks", lambda *a, **k: (_ for _ in ()).throw(AssertionError("không nên query"))
    )
    assert retriever.retrieve_sources({}, project_id=7) == []


def test_vector_store_builds_metadata_filter():
    from src.rag.vector_store_chroma import _build_where

    assert _build_where(project_id=7) == {"project_id": 7}
    assert _build_where(content_types=["b", "a"]) == {"content_type": {"$in": ["a", "b"]}}
    assert _build_where(project_id=7, content_types=["x"]) == {
        "$and": [{"project_id": 7}, {"content_type": {"$in": ["x"]}}]
    }
