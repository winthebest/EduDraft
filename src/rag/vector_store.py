"""ChromaDB vector-store adapter."""
from __future__ import annotations

from functools import lru_cache
from typing import Any

from src.config import get_settings
from src.rag.embeddings import embed_documents, embed_query
from src.rag.schemas import RagChunk, SearchResult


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


def upsert_chunks(chunks: list[RagChunk], *, scope_id: str | None = None) -> None:
    """Embed and upsert chunks into Chroma."""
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
                "scope_id": scope_id or "",
            }
            for c in chunks
        ],
    )


def _build_where(
    *,
    scope_id: str | None = None,
    allowed_ids: set[str] | None = None,
    content_types: list[str] | None = None,
) -> dict[str, Any] | None:
    """Build a Chroma metadata filter so retrieval stays inside the current scope."""
    filters: list[dict[str, Any]] = []
    if scope_id:
        filters.append({"scope_id": scope_id})
    if allowed_ids:
        filters.append({"chunk_id": {"$in": sorted(allowed_ids)}})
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
    scope_id: str | None = None,
    allowed_ids: set[str] | None = None,
    content_types: list[str] | None = None,
) -> list[SearchResult]:
    """Semantic search over the configured Chroma collection.

    ``content_types`` lọc theo nhãn nội dung (vd ["exercise", "quiz_seed"]) cho retrieval
    theo mục 5512. Lọc kiểu MỀM: nếu lọc xong rỗng (nhãn sai/hiếm) thì tự query lại KHÔNG
    lọc content_type để tránh trả về rỗng.
    """
    if not query.strip():
        return []

    collection = get_collection()
    n_results = top_k
    try:
        n_results = min(top_k, collection.count())
    except Exception:
        n_results = top_k
    if n_results <= 0:
        return []

    query_kwargs: dict[str, Any] = {
        "query_embeddings": [embed_query(query)],
        "n_results": n_results,
        "include": ["documents", "metadatas", "distances"],
    }
    where = _build_where(
        scope_id=scope_id, allowed_ids=allowed_ids, content_types=content_types
    )
    if where:
        query_kwargs["where"] = where

    result: dict[str, Any] = collection.query(**query_kwargs)

    documents = result.get("documents", [[]])[0]
    metadatas = result.get("metadatas", [[]])[0]
    distances = result.get("distances", [[]])[0]
    ids = result.get("ids", [[]])[0]

    out: list[SearchResult] = []
    for chunk_id, text, meta, distance in zip(ids, documents, metadatas, distances):
        if allowed_ids and chunk_id not in allowed_ids:
            continue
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

    # Fallback mềm: lọc content_type ra rỗng -> query lại bỏ lọc (giữ scope/allowed_ids).
    if not out and content_types:
        return query_chunks(
            query, top_k=top_k, scope_id=scope_id, allowed_ids=allowed_ids
        )
    return out
