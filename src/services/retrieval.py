"""Retrieval service adapter.

LangGraph imports this module, while the real RAG implementation lives under
`src.rag`. Keeping this adapter means the graph and API do not need to know
whether retrieval is backed by keyword search, ChromaDB, or another vector DB.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from src.rag import retriever as rag_retriever
from src.rag import vector_store as rag_vector_store
from src.rag.chunking import chunk_documents as rag_chunk_documents

logger = logging.getLogger(__name__)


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


def retrieve_documents(
    documents: list[dict[str, Any]],
    context: dict[str, Any],
    *,
    top_k: int = 4,
) -> list[dict[str, Any]]:
    """Adapter cho LangGraph node: nạp-nếu-thiếu rồi retrieve từ kho persistent.

    Mức 1: tài liệu được chunk+embed MỘT LẦN (``ensure_ingested``), sau đó retrieve chỉ
    đọc kho theo ``project_id`` (các dict ``documents`` mang sẵn project_id từ route). Bài
    mới / cache nguội -> ensure_ingested tự nạp; request sau trong phiên chỉ query lại.
    """
    if not documents:
        return []
    project_id = next(
        (d.get("project_id") for d in documents if d.get("project_id") is not None),
        None,
    )
    if project_id is None:
        return []
    rag_retriever.ensure_ingested(documents, project_id=project_id)
    return rag_retriever.retrieve_sources(context, project_id=project_id, top_k=top_k)


def ingest_project(documents: list[dict[str, Any]], *, project_id: int) -> dict[str, int]:
    """Nạp CHỦ ĐỘNG (chunk+embed) toàn bộ tài liệu của project vào kho persistent.

    Tách bước ingest khỏi các bước sinh nội dung (PERSISTENT_RAG_PLAN). Idempotent nhờ ``ensure_ingested``:
    chỉ embed chunk THIẾU + dọn chunk thừa (nội dung đổi) -> gọi lại KHÔNG nhân đôi chunk.
    Truyền TOÀN BỘ tài liệu của project để dọn-thừa tính đúng. Trả ``{chunk_count}`` = số
    chunk của project trong kho sau khi nạp (để báo cáo/hiển thị). Lỗi embed -> raise cho
    caller đánh dấu failed.
    """
    rag_retriever.ensure_ingested(documents, project_id=project_id)
    return {"chunk_count": len(rag_vector_store.existing_chunk_ids(project_id))}


def purge_project(project_id: int) -> None:
    """Dọn chunk của project khỏi vector store (gọi khi xóa project).

    RAG là phụ trợ: thiếu deps/store lỗi KHÔNG được làm gãy việc xóa project -> nuốt lỗi.
    """
    try:
        rag_vector_store.delete_project_chunks(project_id)
    except Exception:  # noqa: BLE001 - dọn kho hỏng không nên chặn xóa project
        # Không chặn xóa project, nhưng để lại traceback để biết chunk có thể còn sót.
        logger.warning("purge_project(%s) lỗi dọn vector store", project_id, exc_info=True)
