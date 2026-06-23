"""Dispatcher vector_store chọn backend theo VECTOR_BACKEND + uỷ quyền đúng hàm."""
from src.config import Settings
from src.rag import vector_store


def test_backend_defaults_to_chroma(monkeypatch):
    monkeypatch.setattr(vector_store, "get_settings", lambda: Settings(vector_backend="chroma"))
    from src.rag import vector_store_chroma

    assert vector_store._backend() is vector_store_chroma


def test_backend_pgvector_when_configured(monkeypatch):
    monkeypatch.setattr(vector_store, "get_settings", lambda: Settings(vector_backend="pgvector"))
    from src.rag import vector_store_pg

    assert vector_store._backend() is vector_store_pg


def test_dispatch_delegates_to_active_backend(monkeypatch):
    calls = {}

    class FakeBackend:
        @staticmethod
        def query_chunks(query, *, top_k, project_id, content_types, query_embedding):
            calls["args"] = (query, top_k, project_id, content_types)
            return ["hit"]

    monkeypatch.setattr(vector_store, "_backend", lambda: FakeBackend)
    out = vector_store.query_chunks("axit", top_k=3, project_id=7, content_types=["exercise"])
    assert out == ["hit"]
    assert calls["args"] == ("axit", 3, 7, ["exercise"])
