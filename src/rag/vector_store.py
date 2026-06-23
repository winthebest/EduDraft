"""Vector-store adapter — DISPATCHER chọn backend theo VECTOR_BACKEND.

- ``chroma`` (mặc định, dev/test): đĩa local, reset khi Render ngủ.
- ``pgvector`` (Postgres/Supabase): cache SỐNG qua restart.

Hai backend cùng interface (vector_store_chroma / vector_store_pg). Caller import từ module
này nên đổi backend KHÔNG phải sửa retriever/retrieval. Test monkeypatch các tên ở đây
(hoặc ở retriever) vẫn hoạt động vì dispatcher chỉ uỷ quyền.
"""
from __future__ import annotations

from src.config import get_settings
from src.rag.schemas import RagChunk, SearchResult


def _backend():
    """Module backend đang chọn (đọc config mỗi lần -> đổi VECTOR_BACKEND có hiệu lực)."""
    if get_settings().vector_backend == "pgvector":
        from src.rag import vector_store_pg as backend
    else:
        from src.rag import vector_store_chroma as backend
    return backend


def upsert_chunks(chunks: list[RagChunk]) -> None:
    return _backend().upsert_chunks(chunks)


def existing_chunk_ids(project_id: int) -> set[str]:
    return _backend().existing_chunk_ids(project_id)


def delete_chunks(ids: set[str] | list[str]) -> None:
    return _backend().delete_chunks(ids)


def delete_project_chunks(project_id: int) -> None:
    return _backend().delete_project_chunks(project_id)


def query_chunks(
    query: str,
    *,
    top_k: int,
    project_id: int | None = None,
    content_types: list[str] | None = None,
    query_embedding: list[float] | None = None,
) -> list[SearchResult]:
    return _backend().query_chunks(
        query,
        top_k=top_k,
        project_id=project_id,
        content_types=content_types,
        query_embedding=query_embedding,
    )
