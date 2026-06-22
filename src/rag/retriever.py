"""High-level RAG retriever orchestration."""
from __future__ import annotations

import hashlib
from typing import Any

from src.config import get_settings
from src.rag.chunking import chunk_documents
from src.rag.ids import stable_chunk_id
from src.rag.schemas import RagChunk, SearchResult
from src.rag.vector_store import query_chunks, upsert_chunks


# Bucket retrieval theo mục giáo án 5512: mỗi bucket = nhóm content_type + gợi ý query
# riêng. content_type khớp nhãn gắn ở chunking.classify_content_type. Lọc content_type là
# MỀM (query_chunks tự fallback bỏ lọc khi rỗng) nên nhãn sai vẫn không trả về rỗng.
#
# QUAN TRỌNG: tập content_types phải khớp đúng nhãn chunking THỰC SỰ phát ra
# (objectives, warmup, core_knowledge, example, figure_caption, activity_question,
# exercise, summary, enrichment). Không liệt kê nhãn chunking không tạo (vd "definition",
# "quiz_seed") vì filter sẽ luôn rỗng -> rơi fallback vô ích. Bucket "objectives" cần để
# neo nguồn cho mục I (giáo viên không còn nhập mục tiêu tay -> tránh AI bịa).
_BUCKETS: dict[str, dict[str, Any]] = {
    "objectives": {
        "content_types": ["objectives"],
        "hint": "mục tiêu bài học yêu cầu cần đạt học xong bài kiến thức năng lực phẩm chất",
    },
    "warmup": {
        "content_types": ["warmup"],
        "hint": "khởi động mở đầu tình huống câu hỏi dẫn nhập",
    },
    "knowledge": {
        # summary (ghi nhớ/tóm tắt cuối bài) là kiến thức -> về knowledge thay vì objectives.
        "content_types": ["core_knowledge", "example", "figure_caption", "summary"],
        "hint": "khái niệm định nghĩa kiến thức trọng tâm ví dụ tóm tắt ghi nhớ",
    },
    "practice": {
        # activity_question (câu hỏi) chỉ ở practice (bỏ khỏi warmup) để không trùng 2 rổ.
        "content_types": ["exercise", "activity_question", "enrichment"],
        "hint": "bài tập luyện tập vận dụng mở rộng câu hỏi",
    },
}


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
    """Index project documents rồi retrieve THEO BUCKET 5512.

    Mỗi bucket (warmup / knowledge / practice) chạy 1 query riêng (query nền + gợi ý) kèm
    lọc content_type, để generator có đủ ngữ liệu cho từng mục giáo án thay vì chỉ top-k
    chung. Gộp kết quả các bucket và dedup theo chunk_id; giữ list phẳng để không đổi hợp
    đồng source_chunks với API/frontend.
    """
    settings = get_settings()
    chunks = chunk_documents(
        documents,
        max_chars=settings.rag_chunk_size,
        overlap=settings.rag_chunk_overlap,
    )
    base_query = build_query(context)
    if not chunks or not base_query.strip():
        return []

    rag_chunks = [_coerce_chunk(chunk, i) for i, chunk in enumerate(chunks)]
    scope_id = _scope_id(rag_chunks)
    allowed_ids = {chunk.id for chunk in rag_chunks}
    upsert_chunks(rag_chunks, scope_id=scope_id)

    per_bucket_k = top_k or settings.rag_top_k
    seen: set[str] = set()
    sources: list[dict[str, Any]] = []
    for bucket in _BUCKETS.values():
        query = f"{base_query} {bucket['hint']}".strip()
        results = query_chunks(
            query,
            top_k=per_bucket_k,
            scope_id=scope_id,
            allowed_ids=allowed_ids,
            content_types=bucket["content_types"],
        )
        for result in results:
            if result.chunk_id in seen:
                continue
            seen.add(result.chunk_id)
            sources.append(result.to_source_chunk())
    return sources
