# BLUEPRINT: Document Ingestion & RAG Grounding

## 1. Goal

Cho phép giáo viên đưa **tài liệu nguồn** (SGK/tham khảo) để giáo án **bám nguồn thật, không bịa** — từ PDF thô (text sạch / scan / text-layer hỏng) đến ngữ liệu truy hồi được theo từng mục 5512, kèm citation minh bạch cho từng ô khung.

## 2. Confirmed Product Decisions

- **Ephemeral theo project** (MVP): mỗi bài có kho riêng, khóa `project_id`; kho SGK dùng chung để **post-MVP** (`PERSISTENT_RAG_PLAN.md`).
- **Embedding mặc định DashScope `text-embedding-v4`** — dùng chung key/base_url với LLM Qwen (không cần key riêng), free 1M token 90 ngày. Voyage là tùy chọn.
- **Vector store**: Chroma (đĩa) cho dev/free; pgvector cho prod — chung 1 interface.
- **Không đổ tài liệu thô vào prompt**: generator chỉ dùng chunk đã truy hồi.
- **Kiểm nội dung là cảnh báo mềm**, không chặn upload.

## 3. Scope

**In:** trích PDF thông minh (text-layer/OCR), chunk 5512, embed, bucket retrieval, citation Method B, cách ly project.
**Out:** kho SGK persistent dùng chung; OCR bảng phức tạp; đa môn/đa lớp.

## 4. Current Repo Baseline

```
src/services/ingest.py         # extract_pdf_smart, ocr_pdf(_azure), _looks_garbled
src/services/content_check.py  # classify_source + reconcile số bài
src/rag/                       # chunking · embeddings · retriever · vector_store(chroma/pg) · schemas · ids
src/services/retrieval.py      # adapter LangGraph
src/services/citations.py      # attach_activity_sources, judge_citation_faithfulness
```

## 5. Architecture

```mermaid
graph TB
    PDF[PDF nguồn] --> EX["extract_pdf_smart"]
    EX -->|text-layer sạch| T[text]
    EX -->|scan / garble| OCR["OCR (Azure / vision Qwen)"] --> T
    T --> CC["content_check (đúng Hóa? bài nào?)"]
    T --> CH["chunk_documents (heading 5512, content_type)"]
    CH --> EN["ensure_ingested (idempotent)"]
    EN --> EMB["embeddings (DashScope v4)"] --> VS[(Chroma / pgvector)]
    Q[context bài học] --> RS["retrieve_sources (4 bucket)"]
    RS --> EMB
    RS --> VS
    RS --> SRC[source_chunks] --> GEN[Generator]
    GEN --> CIT["citations Method B + judge"] --> KHUNG[ô khung có nguồn]
```

## 6. Data Model

```
Chunk        { id: stable_chunk_id, project_id, content, content_type, heading, filename, metadata }
SearchResult { chunk_id, score, content_type, heading, text, filename }
content_type ∈ { objectives, warmup, core_knowledge, example, figure_caption,
                 activity_question, exercise, summary, enrichment }
Collection   = "{name}_{provider}_{model}_{dimension}"   # versioned, đổi embedding không lẫn
```

## 7. Retrieval Policy — Bucket 5512

| Bucket | content_types | Neo cho mục | Query = nền + hint |
|---|---|---|---|
| objectives | objectives | Mục tiêu (I) | "mục tiêu yêu cầu cần đạt…" |
| warmup | warmup | Mở đầu | "khởi động tình huống dẫn nhập" |
| knowledge | core_knowledge, example, figure_caption, summary | Kiến thức | "khái niệm định nghĩa ví dụ tóm tắt" |
| practice | exercise, activity_question, enrichment | Luyện tập | "bài tập vận dụng mở rộng" |

Lọc content_type **mềm** (fallback bỏ lọc khi rỗng); gộp embed 4 query = 1 call; dedup theo `chunk_id`; `rag_top_k=4`/bucket.

## 8. Guardrails

- **Cách ly `project_id`** mọi query (đã đo 0 rò rỉ chéo).
- **Text-layer hỏng** (`_looks_garbled`: `/uni` + Cyrillic) → ép OCR, không đưa rác vào RAG.
- **Không bịa**: trang không đọc được ghi `[không đọc được]`.
- **content_check không raise**: lỗi → degrade heuristic; số bài đối chiếu tất định (không để LLM đoán).
- **File**: `.pdf` ≤10 MB; OCR chạy threadpool (Render 1 worker).

## 9. API Surface

| Endpoint | Vai trò |
|---|---|
| `POST /api/v1/documents/extract-pdf` | trích text (stateless) + verdict content_check |
| `POST /api/v1/projects/{id}/documents` | lưu nguồn sau khi GV rà |
| (nội bộ) `ensure_ingested` / `retrieve_sources` | ingest 1 lần + retrieve theo bucket |

## 10. User Flows

1. **Có tài liệu:** GV dán/upload PDF → hệ trích (OCR nếu cần) + cảnh báo mềm (đúng Hóa? số bài?) → GV rà text → lưu nguồn → generate: retrieve theo bucket → giáo án bám nguồn + citation từng ô.
2. **Không tài liệu:** bỏ qua retrieve → generator dựa ngữ cảnh bài (mock/LLM), không citation.
3. **File scan/hỏng:** `extract_pdf_smart` tự OCR → text sạch → như luồng 1.

---
> Liên quan: [RAG Grounding SPEC/PLAN](../plan/rag-grounding/rag-grounding_SPEC_2.0.md) · [PDF OCR & Validation SPEC/PLAN](../plan/pdf-ocr-validation/pdf-ocr-validation_SPEC_2.0.md).
