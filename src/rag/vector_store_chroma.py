"""ChromaDB vector-store adapter (backend "chroma" — đĩa local, dev/test).

Lưu ý: Render free filesystem ephemeral -> kho này RESET khi service ngủ. Để cache sống
qua restart prod, dùng backend "pgvector" (vector_store_pg.py). Chọn qua VECTOR_BACKEND.
"""
from __future__ import annotations

import logging
from functools import lru_cache
from typing import Any

from src.config import get_settings
from src.rag.embeddings import embed_documents, embed_query
from src.rag.schemas import RagChunk, SearchResult

logger = logging.getLogger(__name__)


@lru_cache
def get_collection():
    """Return the configured Chroma collection."""
    try:
        import chromadb
    except ImportError as exc:
        raise RuntimeError("Missing dependency: install `chromadb` to enable real RAG.") from exc

    settings = get_settings()
    client = chromadb.PersistentClient(path=settings.chroma_persist_dir)
    return client.get_or_create_collection(settings.resolved_collection_name)


def upsert_chunks(chunks: list[RagChunk]) -> None:
    """Embed and upsert chunks into the PERSISTENT Chroma collection.

    Không còn ``scope_id``: kho là persistent cache, mỗi chunk neo theo ``project_id``
    (ổn định qua các request) thay vì hash-request dùng-1-lần. ``id`` ổn định
    (stable_chunk_id) nên upsert lặp lại cùng nội dung = cập nhật, không nhân đôi.
    """
    if not chunks:
        return

    collection = get_collection()
    texts = [c.text for c in chunks]
    collection.upsert(
        ids=[c.id for c in chunks],
        documents=texts,
        embeddings=embed_documents(texts),
        metadatas=[
            {
                **c.metadata,
                "chunk_id": c.id,
                "project_id": c.project_id or -1,
                "doc_id": c.doc_id or -1,
                "filename": c.filename,
                "heading": c.heading,
                "chunk_index": c.chunk_index,
            }
            for c in chunks
        ],
    )


def existing_chunk_ids(project_id: int) -> set[str]:
    """Trả tập chunk_id ĐANG có trong store cho 1 project (cho guard ensure-ingested).

    Soi sự tồn tại THẬT trong Chroma (không tin cờ DB) -> tự lành sau khi store nguội
    (Render free FS ephemeral): thiếu thì caller nạp lại.
    """
    collection = get_collection()
    try:
        result = collection.get(where={"project_id": project_id}, include=[])
    except Exception:
        # Nuốt để ensure_ingested coi như kho rỗng (sẽ nạp lại) — nhưng log traceback:
        # nếu store thật sự hỏng, đây là lý do embed lặp lại mỗi lần (không im lặng).
        logger.warning("existing_chunk_ids(project_id=%s) lỗi, coi như rỗng", project_id, exc_info=True)
        return set()
    return set(result.get("ids", []) or [])


def delete_chunks(ids: set[str] | list[str]) -> None:
    """Xóa chunk theo id (dọn chunk thừa khi tài liệu bị sửa/xóa)."""
    ids = list(ids)
    if ids:
        get_collection().delete(ids=ids)


def delete_project_chunks(project_id: int) -> None:
    """Xóa toàn bộ chunk của 1 project khỏi store (dọn khi xóa project -> không để orphan)."""
    get_collection().delete(where={"project_id": project_id})


def _build_where(
    *,
    project_id: int | None = None,
    content_types: list[str] | None = None,
) -> dict[str, Any] | None:
    """Build a Chroma metadata filter: khóa theo project (persistent) + content_type."""
    filters: list[dict[str, Any]] = []
    if project_id is not None:
        filters.append({"project_id": project_id})
    if content_types:
        filters.append({"content_type": {"$in": sorted(content_types)}})

    if not filters:
        return None
    if len(filters) == 1:
        return filters[0]
    return {"$and": filters}


def query_chunks(
    query: str,
    *,
    top_k: int,
    project_id: int | None = None,
    content_types: list[str] | None = None,
    query_embedding: list[float] | None = None,
) -> list[SearchResult]:
    """Semantic search over the configured Chroma collection.

    Lọc CỨNG theo ``project_id`` (kho persistent dùng chung 1 collection, mỗi project là
    một "ngăn"). ``content_types`` lọc theo nhãn nội dung cho retrieval theo mục 5512,
    kiểu MỀM: lọc xong rỗng (nhãn sai/hiếm) thì query lại KHÔNG lọc content_type (vẫn giữ
    project_id) để tránh trả về rỗng.

    ``query_embedding``: vector câu query đã embed sẵn (vd retrieve_sources gộp embed 4
    bucket trong 1 call) -> truyền vào để KHỎI embed lại từng câu. Không có -> tự embed.
    """
    if query_embedding is None:
        if not query.strip():
            return []
        query_embedding = embed_query(query)

    collection = get_collection()
    n_results = top_k
    try:
        n_results = min(top_k, collection.count())
    except Exception:
        n_results = top_k
    if n_results <= 0:
        return []

    query_kwargs: dict[str, Any] = {
        "query_embeddings": [query_embedding],
        "n_results": n_results,
        "include": ["documents", "metadatas", "distances"],
    }
    where = _build_where(project_id=project_id, content_types=content_types)
    if where:
        query_kwargs["where"] = where

    result: dict[str, Any] = collection.query(**query_kwargs)

    documents = result.get("documents", [[]])[0]
    metadatas = result.get("metadatas", [[]])[0]
    distances = result.get("distances", [[]])[0]
    ids = result.get("ids", [[]])[0]

    out: list[SearchResult] = []
    for chunk_id, text, meta, distance in zip(ids, documents, metadatas, distances):
        out.append(
            SearchResult(
                chunk_id=chunk_id,
                text=text,
                score=round(1 / (1 + float(distance)), 4),
                project_id=None if meta.get("project_id") == -1 else meta.get("project_id"),
                doc_id=None if meta.get("doc_id") == -1 else meta.get("doc_id"),
                filename=meta.get("filename", ""),
                heading=meta.get("heading", ""),
                metadata=meta,
            )
        )
        if len(out) >= top_k:
            break

    # Fallback mềm: lọc content_type ra rỗng -> query lại bỏ lọc (vẫn giữ project_id).
    # Dùng lại query_embedding -> không tốn thêm call embed.
    if not out and content_types:
        return query_chunks(
            query, top_k=top_k, project_id=project_id, query_embedding=query_embedding
        )
    return out
