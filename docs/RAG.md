# RAG Pipeline — EduDraft AI

Tài liệu mô tả tầng **truy hồi nguồn (retrieval)** của EduDraft AI: cách tài liệu giáo viên
dán vào được chunk, embed, lưu vào vector store và truy hồi theo **bucket 5512** để bám sát
nội dung khi agent sinh giáo án.

> Stack hiện tại: **embed bằng Voyage AI (`voyage-4`, 1024 chiều)** + **vector store pgvector
> (Postgres/Supabase)**, chọn backend qua `VECTOR_BACKEND`. Tầng `src.rag` là implementation
> thật; `src.services.retrieval` chỉ là **adapter mỏng** để LangGraph và API không cần biết
> retrieval chạy bằng cơ chế nào.
>
> *(Lịch sử: trước đây dùng SentenceTransformer + ChromaDB local; đã chuyển sang Voyage API +
> pgvector để image production nhẹ — không kéo torch/CUDA ~2GB — và cache RAG sống qua restart.)*

---

## Tổng quan luồng

```mermaid
graph LR
    DOC[documents<br/>dict / RagDocument] --> CH[chunk_documents<br/>tách theo heading + đoạn<br/>+ classify_content_type]
    CTX[lesson context] --> Q[build_query<br/>title + topic + concepts + objectives]
    CH --> EMB[embed_documents<br/>Voyage voyage-4]
    EMB --> UP[upsert_chunks<br/>ensure_ingested 1 lần/project]
    UP --> STORE[("vector store<br/>pgvector / Chroma")]
    Q --> BK[4 bucket 5512<br/>objectives · warmup · knowledge · practice]
    BK --> QE[embed_queries<br/>gộp 4 query → 1 call Voyage]
    QE --> QC[query_chunks<br/>semantic + lọc content_type + project_id]
    STORE --> QC
    QC --> SR[SearchResult] --> SC[source_chunk dict<br/>→ generator prompt]
```

Điểm gọi vào: node `retrieve_node` (`src/agents/nodes/lesson_nodes.py`) gọi
`retrieval.retrieve_documents(documents, context, top_k=…)`. Node chỉ chạy khi project có ít
nhất một document (nhánh `route_after_validate`).

---

## Các bước chi tiết

### 1. Chunking — `src/rag/chunking.py`
- `chunk_documents()` tách mỗi document thành các `RagChunk` theo **heading Markdown** (`#`) và
  **đoạn phân cách bằng dòng trống**, cắt theo `max_chars` / `overlap` (mặc định 800 / 120 từ
  `rag_chunk_size` / `rag_chunk_overlap`).
- Mỗi chunk được gắn **`content_type`** qua `classify_content_type` — nhãn theo mục giáo án:
  `objectives`, `warmup`, `core_knowledge`, `example`, `figure_caption`, `activity_question`,
  `exercise`, `summary`, `enrichment`. Nhãn này dùng để lọc theo bucket lúc truy hồi.
- Mỗi chunk giữ `heading`, `text`, `chunk_index`, `doc_id`, `project_id`, `filename`, `content_type`.

### 2. Stable chunk ID — `src/rag/ids.py`
- `stable_chunk_id()` băm tất định từ `project_id|doc_id|filename|heading|chunk_index|text`.
- ID tất định để mỗi lần nạp lại **upsert đè** đúng vector cũ thay vì tạo bản trùng (idempotent).

### 3. Embedding — `src/rag/embeddings.py` (Voyage AI)
- Dùng **Voyage API** (`voyage_model`, mặc định `voyage-4`; `embedding_dimension`, mặc định 1024).
- Tách `input_type` theo Voyage: **`embed_documents`** (lúc lưu, input_type='document') vs
  **`embed_query` / `embed_queries`** (lúc tìm, input_type='query').
- `embed_queries()` gộp nhiều câu (4 bucket) vào **1 request** — Voyage tính trần theo *request*
  nên 1 call = 1 suất RPM + 1 round-trip; kết quả y hệt embed từng câu.
- Batched ≤1000 text/request. Client nạp **một lần/process** qua `@lru_cache`. Cần `voyageai` +
  `VOYAGE_API_KEY` (thiếu → `RuntimeError` đúng lúc gọi).

### 4. Vector store — `src/rag/vector_store.py` (dispatcher)
- `vector_store.py` là **dispatcher** chọn backend theo `VECTOR_BACKEND`:
  - **`pgvector`** (`vector_store_pg.py`) — lưu vào bảng `rag_chunks` trong Postgres/Supabase;
    cache **sống qua restart** → dùng cho dev & production.
  - **`chroma`** (`vector_store_chroma.py`) — ChromaDB đĩa local (`chroma_persist_dir`); reset khi
    Render ngủ → chỉ tiện thử nhanh.
- Cùng interface: `upsert_chunks`, `existing_chunk_ids`, `delete_chunks`, `delete_project_chunks`,
  `query_chunks(query, top_k, project_id, content_types, query_embedding)`.
- `query_chunks` lọc theo **`project_id`** (cô lập tài liệu giữa các project — chống rò chéo) và
  **`content_types`** (lọc theo bucket; lọc MỀM — rỗng thì tự fallback bỏ lọc).

### 5. Orchestration — `src/rag/retriever.py`
- `build_query(context)`: ghép `title + unit_topic + key_concepts + objectives` thành câu nền.
- `ensure_ingested(documents, project_id)`: chunk + embed + upsert **một lần/project** (Mức 1
  persistent cache). Idempotent nhờ `stable_chunk_id`: chỉ embed chunk CHƯA có trong store, dọn
  chunk thừa (tài liệu sửa/xóa). Soi sự tồn tại THẬT trong store (không tin cờ DB) nên tự lành
  sau khi store nguội.
- `retrieve_sources(context, project_id, top_k)`: truy hồi **theo 4 bucket 5512** —
  `objectives` / `warmup` / `knowledge` / `practice`. Mỗi bucket = nhóm `content_type` + gợi ý
  query riêng; chạy `query_chunks` lọc content_type + khóa `project_id`. Gộp kết quả, **dedup
  theo `chunk_id`**, trả list phẳng `source_chunk` (`doc_id, filename, heading, text, score`) cho
  generator. Chunk đã nạp sẵn qua `ensure_ingested` → bước này **chỉ đọc**, không embed lại tài liệu.

---

## Adapter — `src/services/retrieval.py`

LangGraph và API **chỉ import `src.services.retrieval`**, không import trực tiếp `src.rag`. Adapter
giữ chữ ký hàm ổn định + shape dict cũ (`retrieve_documents(documents, context, top_k)` → bên
trong gọi `ensure_ingested` + `retrieve_sources`). Nhờ vậy đổi vector backend (pgvector ↔ chroma)
mà không sửa graph hay route.

---

## Cấu hình (`.env`)

| Biến | Mặc định | Ý nghĩa |
|------|----------|---------|
| `VECTOR_BACKEND` | `chroma` | `pgvector` (Postgres — dev/prod, sống qua restart) hoặc `chroma` (đĩa local) |
| `VOYAGE_API_KEY` | _(trống)_ | Key Voyage AI — thiếu thì embedding lỗi, RAG trả `[]` |
| `VOYAGE_MODEL` | `voyage-4` | Model embedding Voyage |
| `EMBEDDING_DIMENSION` | `1024` | Số chiều vector |
| `RAG_TOP_K` | `4` | Số chunk truy hồi mỗi bucket |
| `RAG_CHUNK_SIZE` | `800` | Độ dài chunk tối đa (ký tự) |
| `RAG_CHUNK_OVERLAP` | `120` | Độ chồng lấn chunk |
| `CHROMA_PERSIST_DIR` | `./data/chroma` | (chỉ khi `VECTOR_BACKEND=chroma`) thư mục Chroma |
| `RAG_COLLECTION_NAME` | `edudraft_sources` | (chỉ khi Chroma) tên collection |

> Production: `VECTOR_BACKEND=pgvector` + `DATABASE_URL` trỏ Supabase (đã có extension `vector`).

---

## Phụ thuộc & fallback

- Embedding cần `voyageai` + `VOYAGE_API_KEY`; backend `pgvector` cần Postgres có extension `vector`
  (image `pgvector/pgvector` trong `docker-compose.yml`, hoặc Supabase).
- Import **lazy**: thiếu thư viện chỉ báo lỗi khi thực sự cần retrieval, không chặn app khởi động.
- RAG **độc lập với LLM mock fallback**: lỗi retrieval (thiếu key/deps) → trả `[]` an toàn, generator
  vẫn sinh dựa trên lesson context (không đổ thẳng tài liệu thô).
- Project không có document → bỏ qua hoàn toàn nhánh retrieve.

---

## Test

- `tests/test_rag/test_chunking.py` — tách chunk theo heading/đoạn.
- `tests/test_rag/test_ids.py` — tính tất định của `stable_chunk_id`.
- `tests/test_rag/test_bucket_retrieval.py` — truy hồi theo bucket 5512.
- `tests/test_rag/test_vector_store_pg.py` · `test_vector_store_dispatch.py` — backend pgvector + dispatcher.
- `tests/test_rag/test_persistent_cache.py` — `ensure_ingested` idempotent.

```bash
pytest tests/test_rag
```

---

## Hướng phát triển tiếp

- Re-ranking / hybrid (keyword + semantic) nếu cần độ chính xác cao hơn.
- Thư viện nhiều tài liệu dùng lại (kho SGK persistent) thay vì chỉ tài liệu của 1 project.
- Tinh chỉnh `classify_content_type` (giảm nhãn sai để lọc bucket chuẩn hơn).
