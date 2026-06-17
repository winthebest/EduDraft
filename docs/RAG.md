# RAG Pipeline — EduDraft AI

Tài liệu mô tả tầng **truy hồi nguồn (retrieval)** của EduDraft AI: cách tài liệu giáo viên
dán vào được chunk, embed, lưu vào vector store và truy hồi top-k để bám sát nội dung khi
agent sinh giáo án.

> Lưu ý: pipeline đã chuyển từ **RAG-lite (keyword overlap)** sang **semantic search bằng
> ChromaDB + SentenceTransformers**. Tầng `src.rag` là implementation thật; `src.services.retrieval`
> chỉ là **adapter mỏng** để LangGraph và API không cần biết retrieval chạy bằng cơ chế nào.

---

## Tổng quan luồng

```mermaid
graph LR
    DOC[documents<br/>dict / RagDocument] --> CH[chunk_documents<br/>tách theo heading + đoạn]
    CTX[lesson context] --> Q[build_query<br/>title + topic + concepts + objectives]
    CH --> EMB[embed_texts<br/>SentenceTransformer]
    EMB --> UP[upsert_chunks<br/>Chroma collection]
    Q --> QE[embed query]
    UP --> QC[query_chunks<br/>semantic search + scope filter]
    QE --> QC
    QC --> SR[SearchResult] --> SC[source_chunk dict<br/>→ generator prompt]
```

Điểm gọi vào: node `retrieve_node` trong `src/agents/nodes/lesson_nodes.py` gọi
`retrieval.retrieve_documents(documents, context, top_k=4)`. Node này chỉ chạy khi project có
ít nhất một document (nhánh `route_after_validate`).

---

## Các bước chi tiết

### 1. Chunking — `src/rag/chunking.py`
- `chunk_documents()` tách mỗi document thành các `RagChunk` theo **heading Markdown** (`#`) và
  **đoạn phân cách bằng dòng trống**.
- Mỗi chunk giữ `heading`, `text`, `chunk_index`, `doc_id`, `project_id`, `filename`, `metadata`.
- Tham số `max_chars` / `overlap` (mặc định 800 / 120, lấy từ `rag_chunk_size` / `rag_chunk_overlap`)
  hiện **được dành sẵn** cho sliding-window chunking ở bước sau — hiện chưa cắt theo độ dài.
- `document_from_dict()` chuyển dict document từ repository sang `RagDocument` có kiểu.

### 2. Stable chunk ID — `src/rag/ids.py`
- `stable_chunk_id()` băm `sha1(project_id|doc_id|filename|heading|chunk_index|text)`.
- ID **tất định** để mỗi lần generate lại **upsert đè** đúng vector cũ thay vì tạo bản trùng.

### 3. Embedding — `src/rag/embeddings.py`
- `embed_texts()` dùng **SentenceTransformer** (`embedding_model_name`, mặc định
  `paraphrase-multilingual-MiniLM-L12-v2` — hỗ trợ tiếng Việt), `normalize_embeddings=True`.
- Model được nạp **một lần / process** qua `@lru_cache`.
- Import **lazy**: thiếu `sentence-transformers` chỉ báo lỗi khi thực sự cần embed, không chặn app khởi động.

### 4. Vector store — `src/rag/vector_store.py`
- `get_collection()` mở **ChromaDB PersistentClient** tại `chroma_persist_dir` (mặc định
  `./data/chroma`), collection `rag_collection_name` (`edudraft_sources`). Cũng lazy-import + cache.
- `upsert_chunks(chunks, scope_id=...)`: embed rồi upsert kèm metadata (`chunk_id`, `project_id`,
  `doc_id`, `filename`, `heading`, `chunk_index`, `scope_id`).
- `query_chunks(query, top_k, scope_id, allowed_ids)`: semantic search, lọc metadata theo
  `scope_id` + `allowed_ids` để kết quả **chỉ nằm trong tập tài liệu của lần generate hiện tại**
  (tránh rò chunk của project khác trong cùng collection).
- Điểm số trả về: `score = 1 / (1 + distance)` (làm tròn 4 chữ số) — càng gần 1 càng liên quan.

### 5. Orchestration — `src/rag/retriever.py`
- `build_query(context)`: ghép `title + unit_topic + key_concepts + objectives` thành câu truy vấn.
- `retrieve_from_chunks(chunks, query, top_k)`: tính `scope_id` (sha1 của tập chunk id) → upsert →
  query trong phạm vi scope.
- `retrieve_sources(documents, context, top_k)`: chunk → build query → trả `source_chunk` dict
  (`doc_id, filename, heading, text, score`) cho generator.
- `_coerce_chunk()` chấp nhận cả `RagChunk` lẫn dict cũ từ adapter để tương thích ngược.

---

## Adapter — `src/services/retrieval.py`

LangGraph và API **chỉ import `src.services.retrieval`**, không import trực tiếp `src.rag`. Adapter
giữ chữ ký hàm ổn định và shape dict cũ:

| Hàm adapter | Ủy quyền cho | Ghi chú |
|-------------|--------------|---------|
| `retrieve_documents(documents, context, top_k)` | `rag_retriever.retrieve_sources` | **Đường dùng chính** của node graph |
| `retrieve(chunks, query, top_k)` | `rag_retriever.retrieve_from_chunks` | Tương thích chunks-có-sẵn |
| `chunk_documents(documents)` | `rag.chunking.chunk_documents` | Trả lại dict shape cũ |
| `build_query(context)` | `rag_retriever.build_query` | |
| `load_source_documents(dir)` | — | Đọc `sources/*.md` thành document dict |

Nhờ lớp adapter này, có thể đổi vector DB (Chroma → khác) mà không sửa graph hay route.

---

## Cấu hình (`.env`)

| Biến | Mặc định | Ý nghĩa |
|------|----------|---------|
| `CHROMA_PERSIST_DIR` | `./data/chroma` | Thư mục Chroma lưu vector |
| `RAG_COLLECTION_NAME` | `edudraft_sources` | Tên collection |
| `EMBEDDING_MODEL_NAME` | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | Model embedding (đa ngữ, có tiếng Việt) |
| `RAG_TOP_K` | `4` | Số chunk truy hồi |
| `RAG_CHUNK_SIZE` | `800` | (dành sẵn) độ dài chunk tối đa |
| `RAG_CHUNK_OVERLAP` | `120` | (dành sẵn) độ chồng lấn chunk |

---

## Phụ thuộc & fallback

- Cần `chromadb` và `sentence-transformers` để retrieval thật chạy. Cả hai **import lazy**:
  - Thiếu thư viện → báo `RuntimeError("Missing dependency: install ... to enable real RAG.")`
    đúng lúc gọi, không làm hỏng phần còn lại của app.
- RAG **độc lập với LLM mock fallback**: kể cả khi không có `OPENAI_API_KEY`, retrieval vẫn chạy nếu
  thư viện có sẵn; ngược lại generator vẫn sinh nội dung (mock) khi không có document.
- Project không có document → bỏ qua hoàn toàn nhánh retrieve, generator chạy bằng context thuần.

---

## Test

- `tests/test_rag/test_chunking.py` — tách chunk theo heading/đoạn.
- `tests/test_rag/test_ids.py` — tính tất định của `stable_chunk_id`.
- `tests/test_rag/test_retriever_imports.py` — import an toàn khi chưa cài dependency nặng.

```bash
pytest tests/test_rag
```

---

## Hướng phát triển tiếp

- Sliding-window chunking dùng `max_chars` / `overlap` đã chừa sẵn.
- Lọc theo `project_id` ở tầng store để chia sẻ collection nhiều project an toàn hơn.
- Re-ranking / hybrid (keyword + semantic) nếu cần độ chính xác cao hơn.
