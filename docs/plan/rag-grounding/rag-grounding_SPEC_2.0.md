# RAG Grounding — Tổng quan (Overview)

> Truy hồi ngữ liệu từ tài liệu nguồn (SGK/tham khảo) để giáo án **bám nguồn thật**, không bịa. Chunk theo mục 5512 → embed → truy hồi theo **bucket** khớp từng mục giáo án + gắn **citation** cho từng ô khung.

**Nguồn code:** `src/rag/` (chunking · embeddings · retriever · vector_store · schemas · ids) · `src/services/retrieval.py` · `src/services/citations.py`

---

## Tóm tắt (Executive Summary)

Chatbot tổng quát dễ bịa nội dung khi không có nguồn. RAG Grounding giải quyết bằng: giáo viên dán/upload tài liệu nguồn → hệ thống **chunk theo heading Markdown** (thiết kế cho OCR SGK), gắn **content_type** cho mỗi chunk (objectives/warmup/core_knowledge/example/exercise…), **embed** (DashScope text-embedding-v4, dùng chung key Qwen) và nạp vào **Chroma/pgvector** khóa theo `project_id`.

Khi sinh giáo án, retrieval chạy theo **4 bucket 5512** — mỗi mục giáo án (mục tiêu · khởi động · kiến thức · luyện tập) có 1 query riêng + lọc content_type — để mỗi phần có đúng ngữ liệu. Sau khi sinh khung, **citation Method B (truy hồi ngược)** gắn nguồn cho từng ô, có LLM judge lọc trích dẫn lệch ý.

## Mục tiêu (Goals)

- **Grounding có căn cứ**: mỗi mục giáo án lấy ngữ liệu đúng loại (bucket theo content_type).
- **Cách ly project**: chunk khóa `project_id`, không rò rỉ chéo giữa các bài.
- **Rẻ + nhanh**: embed 1 lần/phiên (persistent cache idempotent), query gộp 1 call.
- **Citation minh bạch**: gắn nguồn cho từng ô khung + lọc trích dẫn lệch (judge).

### Non-goals

- KHÔNG là kho SGK dùng chung (RAG hiện **ephemeral theo project**; hướng persistent xem `PERSISTENT_RAG_PLAN.md`).
- KHÔNG tự OCR ở tầng này — nhận text đã trích (xem [pdf-ocr-validation](../pdf-ocr-validation/pdf-ocr-validation_SPEC_2.0.md)).

## Kiến trúc

```
documents(text) ─▶ chunk_documents ─▶ [Chunk{content_type, project_id, id}]
                        │ (heading Markdown + gộp ~800 char, overlap 120, lọc nhiễu)
                        ▼
                  ensure_ingested (idempotent theo stable_chunk_id)
                        │ embed CHỈ chunk mới (DashScope v4, batch ≤10) ─▶ upsert
                        ▼
                  Vector store (Chroma đĩa / pgvector) — collection versioned
                        ▲
retrieve_sources ───────┘  4 bucket × query(nền + hint) + lọc content_type + project_id
                           gộp embed 4 query = 1 call ; dedup theo chunk_id
```

### 4 bucket 5512 (`retriever._BUCKETS`)

| Bucket | content_types | Neo cho mục |
|---|---|---|
| `objectives` | objectives | Mục tiêu (I) — tránh AI bịa mục tiêu |
| `warmup` | warmup | Hoạt động mở đầu |
| `knowledge` | core_knowledge, example, figure_caption, summary | Kiến thức trọng tâm |
| `practice` | exercise, activity_question, enrichment | Luyện tập / vận dụng |

> Lọc content_type là **mềm**: `query_chunks` tự bỏ lọc khi kết quả rỗng → nhãn sai vẫn không trả về rỗng.

## Node/Chunk schema (`src/rag/schemas.py`)

```
Chunk { id (stable_chunk_id), project_id, content, content_type, heading, filename, metadata }
SearchResult { chunk_id, score, content_type, heading, text, filename → to_source_chunk() }
```

`content_type` gắn rule-based trên heading + đầu đoạn (`chunking.classify_content_type`): objectives · warmup · core_knowledge · example · figure_caption · activity_question · exercise · summary · enrichment.

## Embedding (`src/rag/embeddings.py`)

- **DashScope `text-embedding-v4`** (mặc định) — OpenAI-compatible, **dùng chung `OPENAI_API_KEY`/`OPENAI_BASE_URL`** với LLM Qwen (không cần key riêng); free 1M token 90 ngày; dim 1024; batch ≤10; 100+ ngôn ngữ.
- **Voyage** (tùy chọn) — cần `VOYAGE_API_KEY`; có `input_type` document/query; batch ≤1000.
- Collection **versioned** theo `provider_model_dimension` → đổi embedding không lẫn vector cũ.

## Citation Method B — truy hồi ngược (`citations.py`)

Sau khi sinh khung, với MỖI hoạt động: lấy nội dung đã sinh (b) + mục tiêu (a) làm query → truy hồi chunk gần nhất (top-k `rag_citation_top_k=2`, ngưỡng `min_score=0.5`) → gắn làm nguồn cho ô. **LLM judge** (`rag_citation_judge=True`) lọc trích dẫn lệch ý (faithful/unfaithful).

## Guardrails

- Cách ly `project_id` ở mọi query (chống rò rỉ chéo — đã đo 0 rò rỉ).
- Filter content_type mềm + fallback → không trả rỗng.
- Grounding: generator chỉ dùng chunk truy hồi, không đổ tài liệu thô vào prompt.

## Backing / Đo lường

Đo thật (`eval/eval_retrieval.py`): 2 bài SGK Hóa 10, knowledge hit 3/3, rò rỉ chéo 0, cosine 0.58–0.71. RAGAS: Context Precision 0.86 · Recall 0.83 (`eval/ragas_eval.py`).

## Identified Gaps — Defer post-MVP

- **Persistent RAG** (kho SGK tái dùng across project) — hiện ephemeral/project.
- Lọc bảng OCR vụn (`<td>`) còn sót; tinh chỉnh `classify_content_type` cho nhãn `warmup`.
- Render free FS ephemeral → store nguội mất; `ensure_ingested` tự lành bằng cách soi tồn tại THẬT trong Chroma.

## CHANGELOG

### v2.0
- Đổi embedding Voyage → DashScope text-embedding-v4 (free, chung key Qwen).
- Bucket retrieval 4 rổ 5512 + gộp embed 4 query = 1 call.
- Citation Method B + LLM judge faithfulness.

### v1.0
- RAG-lite: chunk cố định + top-k phẳng, embedding Voyage.
