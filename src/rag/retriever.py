"""High-level RAG retriever orchestration."""

from __future__ import annotations

from typing import Any

from src.config import get_settings
from src.rag.chunking import chunk_documents
from src.rag.embeddings import embed_queries
from src.rag.vector_store import (
    delete_chunks,
    existing_chunk_ids,
    query_chunks,
    upsert_chunks,
)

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


def ensure_ingested(documents: list[dict[str, Any]], *, project_id: int) -> None:
    """Nạp chunk của project vào vector store MỘT LẦN (Mức 1 persistent cache).

    Idempotent nhờ ``stable_chunk_id``: chỉ embed chunk CHƯA có trong store; chunk thừa
    (tài liệu đã sửa/xóa -> id đổi) thì dọn. Soi sự tồn tại THẬT trong Chroma (không tin
    cờ DB) nên tự lành sau khi store nguội (Render free FS ephemeral): generate đầu phiên
    embed 1 lần, các request sau (regen/checklist) chỉ query lại.
    """
    settings = get_settings()
    chunks = chunk_documents(
        documents,
        max_chars=settings.rag_chunk_size,
        overlap=settings.rag_chunk_overlap,
    )
    if not chunks:
        return

    fresh_ids = {c.id for c in chunks}
    existing = existing_chunk_ids(project_id)

    stale = existing - fresh_ids
    if stale:
        delete_chunks(stale)

    to_add = [c for c in chunks if c.id not in existing]
    if to_add:
        upsert_chunks(to_add)


def retrieve_sources(
    context: dict[str, Any],
    *,
    project_id: int,
    top_k: int | None = None,
) -> list[dict[str, Any]]:
    """Retrieve TỪ KHO theo BUCKET 5512 (không chunk/embed lại tài liệu).

    Mỗi bucket (objectives / warmup / knowledge / practice) chạy 1 query riêng (query nền
    + gợi ý) kèm lọc content_type + khóa ``project_id``, để generator có đủ ngữ liệu cho
    từng mục giáo án. Gộp kết quả các bucket và dedup theo chunk_id; giữ list phẳng để
    không đổi hợp đồng source_chunks với API/frontend. Chunk được nạp sẵn qua
    ``ensure_ingested`` -> đây chỉ đọc, không tốn embed tài liệu.
    """
    settings = get_settings()
    base_query = build_query(context)
    if not base_query.strip():
        return []

    buckets = list(_BUCKETS.values())
    queries = [f"{base_query} {b['hint']}".strip() for b in buckets]
    # GỘP embed 4 câu query bucket vào 1 call Voyage (thay vì 4): Voyage đếm trần theo
    # REQUEST nên 1 call = 1 suất RPM + 1 round-trip; vector ra y hệt embed từng câu.
    embeddings = embed_queries(queries)

    per_bucket_k = top_k or settings.rag_top_k
    seen: set[str] = set()
    sources: list[dict[str, Any]] = []
    for bucket, query, query_embedding in zip(buckets, queries, embeddings):
        results = query_chunks(
            query,
            top_k=per_bucket_k,
            project_id=project_id,
            content_types=bucket["content_types"],
            query_embedding=query_embedding,
        )
        for result in results:
            if result.chunk_id in seen:
                continue
            seen.add(result.chunk_id)
            sources.append(result.to_source_chunk())
    return sources
