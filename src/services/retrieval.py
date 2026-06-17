"""Retrieval service adapter.

LangGraph imports this module, while the real RAG implementation lives under
`src.rag`. Keeping this adapter means the graph and API do not need to know
whether retrieval is backed by keyword search, ChromaDB, or another vector DB.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from src.rag import retriever as rag_retriever
from src.rag.chunking import chunk_documents as rag_chunk_documents


def load_source_documents(source_dir: str | Path, *, project_id: int | None = None) -> list[dict[str, Any]]:
    """Load `sources/*.md` files as document dicts usable by the RAG pipeline."""
    root = Path(source_dir)
    docs: list[dict[str, Any]] = []
    for idx, path in enumerate(sorted(root.glob("*.md")), start=1):
        docs.append(
            {
                "id": idx,
                "project_id": project_id,
                "filename": path.name,
                "content": path.read_text(encoding="utf-8"),
                "metadata": {"source_path": str(path)},
            }
        )
    return docs


def chunk_documents(documents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Compatibility wrapper: return chunks in the old dict shape."""
    return [
        {
            "id": chunk.id,
            "project_id": chunk.project_id,
            "doc_id": chunk.doc_id,
            "filename": chunk.filename,
            "heading": chunk.heading,
            "text": chunk.text,
            "chunk_index": chunk.chunk_index,
            "metadata": chunk.metadata,
        }
        for chunk in rag_chunk_documents(documents)
    ]


def build_query(context: dict[str, Any]) -> str:
    """Compatibility wrapper for query construction."""
    return rag_retriever.build_query(context)


def retrieve(chunks: list[dict[str, Any]], query: str, top_k: int = 4) -> list[dict[str, Any]]:
    """Compatibility wrapper: semantic search prepared chunks with real RAG."""
    return [
        result.to_source_chunk()
        for result in rag_retriever.retrieve_from_chunks(chunks, query, top_k=top_k)
    ]


def retrieve_documents(
    documents: list[dict[str, Any]],
    context: dict[str, Any],
    *,
    top_k: int = 4,
) -> list[dict[str, Any]]:
    """Preferred adapter for LangGraph nodes: documents + context -> source chunks."""
    return rag_retriever.retrieve_sources(documents, context, top_k=top_k)


def documents_as_sources(
    documents: list[dict[str, Any]],
    *,
    max_chars_per_doc: int = 4000,
    max_sources: int = 6,
) -> list[dict[str, Any]]:
    """Direct-injection (no RAG): đưa thẳng text tài liệu vào prompt.

    Đủ dùng cho 1 bài SGK ngắn — không cần chunk/embedding/vector DB. Mỗi tài liệu
    thành 1 source (cắt còn ``max_chars_per_doc`` ký tự), giữ đúng shape source chunk
    để generator/Editor dùng như cũ.
    """
    sources: list[dict[str, Any]] = []
    for doc in documents:
        content = (doc.get("content") or "").strip()
        if not content:
            continue
        sources.append(
            {
                "doc_id": doc.get("id"),
                "filename": doc.get("filename", ""),
                "heading": "",
                "text": content[:max_chars_per_doc],
                "score": 1.0,
            }
        )
        if len(sources) >= max_sources:
            break
    return sources
