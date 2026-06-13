"""High-level RAG retriever orchestration."""
from __future__ import annotations

import hashlib
from typing import Any

from src.config import get_settings
from src.rag.chunking import chunk_documents
from src.rag.ids import stable_chunk_id
from src.rag.schemas import RagChunk, SearchResult
from src.rag.vector_store import query_chunks, upsert_chunks


def build_query(context: dict[str, Any]) -> str:
    """Build a semantic query from lesson context."""
    parts = [
        context.get("title", ""),
        context.get("unit_topic", ""),
        " ".join(context.get("key_concepts", []) or []),
        " ".join(context.get("objectives", []) or []),
    ]
    return " ".join(p for p in parts if p).strip()


def _coerce_chunk(chunk: RagChunk | dict[str, Any], index: int) -> RagChunk:
    """Accept old dict chunks from the service adapter and convert to RagChunk."""
    if isinstance(chunk, RagChunk):
        return chunk
    rag_chunk = RagChunk(
        id=str(chunk.get("id") or ""),
        project_id=chunk.get("project_id"),
        doc_id=chunk.get("doc_id"),
        filename=chunk.get("filename", ""),
        heading=chunk.get("heading", ""),
        text=chunk.get("text", ""),
        chunk_index=int(chunk.get("chunk_index", index)),
        metadata=chunk.get("metadata") or {},
    )
    if rag_chunk.id:
        return rag_chunk
    return RagChunk(
        id=stable_chunk_id(rag_chunk),
        project_id=rag_chunk.project_id,
        doc_id=rag_chunk.doc_id,
        filename=rag_chunk.filename,
        heading=rag_chunk.heading,
        text=rag_chunk.text,
        chunk_index=rag_chunk.chunk_index,
        metadata=rag_chunk.metadata,
    )


def _scope_id(chunks: list[RagChunk]) -> str:
    """Identify the current retrieval document set for Chroma filtering."""
    raw = "|".join(sorted(chunk.id for chunk in chunks))
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def retrieve_from_chunks(
    chunks: list[RagChunk | dict[str, Any]],
    query: str,
    *,
    top_k: int | None = None,
) -> list[SearchResult]:
    """Index prepared chunks, then run semantic search over Chroma."""
    if not chunks or not query.strip():
        return []
    settings = get_settings()
    rag_chunks = [_coerce_chunk(chunk, i) for i, chunk in enumerate(chunks)]
    scope_id = _scope_id(rag_chunks)
    allowed_ids = {chunk.id for chunk in rag_chunks}
    upsert_chunks(rag_chunks, scope_id=scope_id)
    return query_chunks(
        query,
        top_k=top_k or settings.rag_top_k,
        scope_id=scope_id,
        allowed_ids=allowed_ids,
    )


def retrieve_sources(
    documents: list[dict[str, Any]],
    context: dict[str, Any],
    *,
    top_k: int | None = None,
) -> list[dict[str, Any]]:
    """Index project documents and return source chunks for generator prompts."""
    settings = get_settings()
    chunks = chunk_documents(
        documents,
        max_chars=settings.rag_chunk_size,
        overlap=settings.rag_chunk_overlap,
    )
    query = build_query(context)
    return [r.to_source_chunk() for r in retrieve_from_chunks(chunks, query, top_k=top_k or settings.rag_top_k)]
