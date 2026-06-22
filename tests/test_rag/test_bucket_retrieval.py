"""Test B3 — retrieve_node dùng RAG bucket + to_source_chunk mang content_type."""
from src.agents.nodes.lesson_nodes import retrieve_node
from src.rag.retriever import _BUCKETS
from src.rag.schemas import SearchResult
from src.services import retrieval


def test_retrieve_node_uses_rag(monkeypatch):
    # retrieve_node luôn dùng RAG (retrieve_documents) và truyền top_k=rag_top_k.
    captured = {}

    def fake_retrieve_documents(documents, context, *, top_k):
        captured["top_k"] = top_k
        return [{"filename": documents[0]["filename"], "text": "x", "content_type": "example"}]

    monkeypatch.setattr(retrieval, "retrieve_documents", fake_retrieve_documents)
    out = retrieve_node(
        {"documents": [{"id": 1, "filename": "sgk.md", "content": "..."}], "context": {"title": "Axit"}}
    )
    assert out["sources"][0]["filename"] == "sgk.md"
    assert captured["top_k"] == 4  # rag_top_k mặc định


def test_retrieve_node_empty_documents():
    out = retrieve_node({"documents": [], "context": {}})
    assert out["sources"] == []


def test_retrieve_node_returns_empty_on_rag_error(monkeypatch):
    # RAG lỗi -> trả rỗng (không còn fallback direct-injection), generate vẫn chạy.
    def boom(documents, context, *, top_k):
        raise RuntimeError("chromadb chưa cài")

    monkeypatch.setattr(retrieval, "retrieve_documents", boom)
    out = retrieve_node({"documents": [{"id": 1, "filename": "x", "content": "y"}], "context": {}})
    assert out["sources"] == []


def test_to_source_chunk_includes_content_type():
    r = SearchResult(
        text="Bài 1...",
        score=0.9,
        chunk_id="c1",
        metadata={"content_type": "exercise"},
    )
    assert r.to_source_chunk()["content_type"] == "exercise"


def test_buckets_cover_5512_sections():
    # 4 bucket cho mục 5512 (objectives neo mục I); mỗi bucket có content_types + hint.
    assert set(_BUCKETS) == {"objectives", "warmup", "knowledge", "practice"}
    for cfg in _BUCKETS.values():
        assert cfg["content_types"] and cfg["hint"]


def test_buckets_only_reference_emitted_content_types():
    # Nhãn bucket phải nằm trong tập chunking THỰC SỰ phát ra (không có nhãn chết).
    emitted = {
        "objectives", "warmup", "core_knowledge", "example", "figure_caption",
        "activity_question", "exercise", "summary", "enrichment",
    }
    used = {ct for cfg in _BUCKETS.values() for ct in cfg["content_types"]}
    assert used <= emitted, f"Bucket tham chiếu nhãn chunking không tạo: {used - emitted}"
