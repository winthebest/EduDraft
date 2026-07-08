# PLAN_2.0.md — RAG Grounding

> Kế hoạch triển khai truy hồi có căn cứ + citation. Spec: [`rag-grounding_SPEC_2.0.md`](rag-grounding_SPEC_2.0.md).

## 1. Tech Stack

| Thành phần | Lựa chọn | Ghi chú |
|---|---|---|
| Chunking | rule-based theo heading Markdown | thiết kế cho OCR SGK, gắn content_type |
| Embedding | **DashScope text-embedding-v4** (mặc định) / Voyage | dùng chung key Qwen; dim 1024; batch ≤10 |
| Vector store | **Chroma** (đĩa, dev/free) / **pgvector** (prod) | dispatch qua `vector_store.py` |
| Citation | truy hồi ngược + LLM judge | `services/citations.py` |

## 2. Environment Variables

```bash
# Embedding
EMBEDDING_PROVIDER=dashscope        # dashscope (mặc định) | voyage
EMBEDDING_MODEL=text-embedding-v4
EMBEDDING_DIMENSION=1024
# dashscope dùng chung OPENAI_API_KEY / OPENAI_BASE_URL; voyage cần VOYAGE_API_KEY

# RAG
RAG_COLLECTION_NAME=edudraft_sources
RAG_TOP_K=4
RAG_CHUNK_SIZE=800
RAG_CHUNK_OVERLAP=120
RAG_CITATION_TOP_K=2
RAG_CITATION_MIN_SCORE=0.5
RAG_CITATION_JUDGE=true
```

## 3. Data & Store Changes

- `Chunk.id = stable_chunk_id(...)` → idempotent upsert (embed chỉ chunk mới).
- Collection versioned: `{name}_{provider}_{model}_{dimension}` → đổi embedding không lẫn vector cũ.
- Mọi query khóa `project_id` + lọc `content_types` (mềm, fallback bỏ lọc khi rỗng).

## 4. Project Structure

```
src/rag/
├── chunking.py            # chunk_documents, clean_ocr_text, classify_content_type
├── embeddings.py          # embed_queries/embed_documents (dashscope|voyage), retry
├── retriever.py           # _BUCKETS, build_query, ensure_ingested, retrieve_sources
├── vector_store.py        # dispatch upsert/query/delete/existing_chunk_ids
├── vector_store_chroma.py # backend Chroma (đĩa)
├── vector_store_pg.py     # backend pgvector
├── schemas.py             # Chunk, SearchResult
└── ids.py                 # stable_chunk_id
src/services/
├── retrieval.py           # adapter LangGraph gọi (build_query, retrieve_documents, ingest_project)
└── citations.py           # attach_activity_sources, judge_citation_faithfulness (Method B)
```

## 5. API / Điểm tích hợp

- Ingest: `ensure_ingested(documents, project_id=...)` gọi 1 lần đầu phiên generate.
- Retrieve: `retrieve_sources(context, project_id=...)` — trả list phẳng `source_chunks` (giữ hợp đồng với API/FE).
- Citation: `attach_activity_sources(procedure, project_id=...)` sau khi sinh khung.

## 6. Implementation Phases

### Phase 1 — Chunking theo mục
`chunk_documents` gộp đoạn ~800 char/overlap 120 theo heading; `clean_ocr_text` lọc nhiễu (bảng `<td>`, ballot ☐); `classify_content_type` gắn nhãn.

### Phase 2 — Embedding adapter
`embeddings.py` dispatch dashscope/voyage; retry lỗi thoáng qua; batch đúng trần từng provider.

### Phase 3 — Vector store + idempotent ingest
`vector_store` dispatch Chroma/pg; `ensure_ingested` soi `existing_chunk_ids` THẬT, chỉ embed chunk mới, dọn chunk stale.

### Phase 4 — Bucket retrieval 5512
`_BUCKETS` (objectives/warmup/knowledge/practice); gộp embed 4 query = 1 call; dedup theo chunk_id.

### Phase 5 — Citation Method B
`attach_activity_sources` truy hồi ngược cho từng ô; `judge_citation_faithfulness` lọc lệch ý.

### Phase 6 — Persistent RAG *(post-MVP)*
Kho SGK tái dùng across project (xem `PERSISTENT_RAG_PLAN.md`).

## 7. Key Dependencies

```
chromadb>=0.5.0
openai>=1.0.0            # client DashScope embedding (OpenAI-compatible)
voyageai>=0.3.0          # tùy chọn
# pgvector: sqlalchemy + psycopg2-binary
```

## 8. Rủi ro & Giải pháp

| Rủi ro | Giải pháp |
|---|---|
| Rate-limit embedding (Voyage 3 RPM free) | mặc định DashScope (free 1M/90 ngày); gộp query; retry backoff |
| Render free FS ephemeral → Chroma nguội mất | `ensure_ingested` idempotent, soi tồn tại thật → tự embed lại đầu phiên |
| Nhãn content_type sai → filter rỗng | lọc mềm + fallback bỏ lọc trong `query_chunks` |
| Rò rỉ chéo giữa project | khóa `project_id` mọi query (đã đo 0 rò rỉ) |
| Trích dẫn lệch ý | LLM judge faithfulness lọc trước khi gắn |

## 9. Milestones

- **M1** — Chunk + embed + upsert/query Chroma (retrieve trả chunk đúng project).
- **M2** — Bucket retrieval 5512 + dedup.
- **M3** — Citation Method B + judge.
- **M4** — Đo retrieval (hit 3/3, 0 rò rỉ) + RAGAS precision/recall.

## CHANGELOG

### v2.0 — DashScope embedding + bucket 5512 + citation Method B
### v1.0 — RAG-lite (chunk cố định, top-k phẳng, Voyage)
