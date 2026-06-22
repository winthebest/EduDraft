# Tổng hợp nâng cấp pipeline RAG cho giáo án 5512

Tài liệu này tóm tắt: **(1) ban đầu pipeline ra sao**, **(2) kế hoạch thay đổi**, **(3) đã làm được những gì**. Bối cảnh: app EduDraft sinh giáo án theo mẫu CV 5512 từ SGK Hóa học (PDF scan).

---

## 1. Ban đầu — pipeline cũ và vấn đề

Luồng dữ liệu cũ:

```
PDF → OCR → text phẳng → (giáo viên rà, lưu) → chunk thô → embedding local → ChromaDB
                                                                    ↓
                                          generate: gộp ~4 chunk giống nhất → LLM tự điền cả 5512
```

**Các vấn đề:**

| Khâu | Vấn đề ban đầu |
|---|---|
| OCR | Azure `prebuilt-read` chỉ lấy `lines` → **vứt cấu trúc trang** (tiêu đề, bảng, số trang trộn thành cục chữ phẳng). |
| Chunking | Cắt theo **mỗi dòng trống**, `max_chars`/`overlap` bị `del` (không dùng) → **băm vụn** (~140 chunk/bài, ~60 ký tự/chunk). |
| Metadata | Chunk **không có `content_type`** → không biết đâu là kiến thức/bài tập/khởi động. |
| Embedding | SentenceTransformers local (384 chiều). |
| Retrieval | **1 query chung** → similarity thuần → gộp 1 cục phẳng cho LLM tự đoán mục 5512. |
| Luồng thật | `retrieve_node` dùng **direct-injection** (`documents_as_sources`) — RAG/Chroma thực ra **chưa được dùng**. |
| `schema.py` | File định nghĩa schema giàu (Document/Page/Chunk + `ContentType`) ở repo gốc nhưng **mồ côi** — không nối vào đâu. |

---

## 2. Kế hoạch thay đổi

Triển khai **incremental** (từng bước nhỏ, an toàn, test xanh trước khi đi tiếp):

- **B1 — OCR có cấu trúc**: đổi Azure sang `prebuilt-layout` + output Markdown (tiêu đề `#`, bảng, caption).
- **B2 — gắn nhãn**: chunking gắn `content_type` (rule-based) vào metadata, lọc được ở vector store.
- **Embedding** — đổi sang Voyage `voyage-4` (provider-switch, fallback local).
- **B3 — bucket retrieval**: mỗi mục 5512 (khởi động/kiến thức/luyện tập) một query + filter content_type, gộp + dedup.
- **Sửa chunk**: gộp theo kích thước + overlap, lọc nhiễu Markdown, tinh chỉnh luật content_type.

Nguyên tắc xuyên suốt: **fallback an toàn** (thiếu key → local; RAG lỗi → direct-injection; filter rỗng → bỏ lọc), và **gate sau cờ** để không đổi hành vi mặc định.

---

## 3. Đã làm được những gì

### B1 — OCR Markdown ✅
- `src/services/ingest.py`: `_azure_analyze` đổi `prebuilt-read` → `prebuilt-layout` + `output_content_format=MARKDOWN`; `ocr_pdf_azure` lấy `result.content` (Markdown) theo từng cụm trang.
- Kết quả thật: Bài 7 (8 trang) và Bài 2 (5 trang) OCR ra Markdown có `#`/`##`/`###`, bảng `<table>`, `<figcaption>`.

### B2 — content_type + filter ✅
- `src/rag/chunking.py`: `classify_content_type` (regex theo heading + nội dung) gắn nhãn vào `metadata` mỗi chunk → tự vào ChromaDB.
- `src/rag/vector_store.py`: `_build_where`/`query_chunks` nhận `content_types`, lọc **mềm + fallback** (lọc rỗng → query lại bỏ lọc).
- Giá trị nhãn khớp enum `ContentType` trong `schema.py`.

### Embedding → Voyage ✅
- `src/config.py`: `embedding_provider`, `voyage_api_key`, `voyage_model="voyage-4"`, `embedding_dimension=1024`; property `resolved_embedding_provider` (thiếu key → local) và `resolved_collection_name` (gắn `_voyage_1024` để đổi model không lỗi dimension).
- `src/rag/embeddings.py`: viết lại — `embed_documents`/`embed_query` (đúng `input_type` của Voyage), nhánh Voyage (SDK `voyageai`, chia lô ≤1000) + fallback local SentenceTransformers.
- `src/rag/vector_store.py`: dùng `resolved_collection_name`, gọi `embed_documents`/`embed_query`.
- `requirements.txt` + `.env.example`: thêm `voyageai`, `VOYAGE_API_KEY`, `EMBEDDING_PROVIDER`...

### B3 — bucket retrieval ✅
- `src/rag/retriever.py`: 3 bucket 5512 — `warmup` / `knowledge` / `practice` → nhóm content_type + gợi ý query. `retrieve_sources` upsert 1 lần rồi query từng bucket (filter content_type), **gộp + dedup** thành list phẳng (giữ nguyên hợp đồng `source_chunks`).
- `src/rag/schemas.py`: `to_source_chunk` mang thêm `content_type`.
- `src/agents/nodes/lesson_nodes.py`: `retrieve_node` — cờ `rag_enabled` → RAG bucket; **fallback direct-injection** khi tắt/lỗi/rỗng.
- `src/services/generator.py`: prompt gắn nhãn `content_type` cho mỗi nguồn.
- `src/config.py` + `.env.example`: cờ `rag_enabled` (mặc định **False**).

### Sửa chunk (sau khi test file thật) ✅
- `src/rag/chunking.py`: gộp đoạn theo mục tới `max_chars` (dùng thật) + `overlap`; lọc nhiễu (`<figure>`, comment trang, heading rác icon `## 8`/`#### ?`); giữ text `<figcaption>`; tinh chỉnh luật (`Bài N.`=exercise, `Học xong bài`=objectives).
- **Trước/sau (Bài 2)**: 140 chunk (~60 ký tự) → **16 chunk (~502 ký tự)**; content_type: `objectives:1, enrichment:2, exercise:3, core_knowledge:10`.

### Kiểm thử
- Toàn bộ **78 test xanh** (offline, không gọi API/Azure nhờ fallback local + cờ tắt mặc định).
- Đã chạy OCR thật Bài 7 + Bài 2 (Azure) và đo lại chunking.

---

## 4. Trạng thái hiện tại & cấu hình

**RAG là đường DUY NHẤT** — đã xóa direct-injection (`documents_as_sources`) và cờ
`rag_enabled`. Mọi lần generate/regenerate-field đều: tài liệu → chunk (có content_type)
→ embed → 3 query bucket → generator dùng đúng ngữ liệu cho từng mục 5512.

**Embedding mặc định `local`** (SentenceTransformers, offline). Lần đầu chạy thật sẽ **tải
model ~420MB** (cần mạng 1 lần). Muốn dùng Voyage thì đặt trong `.env`:
```
EMBEDDING_PROVIDER=voyage
VOYAGE_API_KEY=<key>
```
và `pip install voyageai`.

RAG lỗi (thiếu chromadb/embedding) → generate **vẫn chạy nhưng không kèm nguồn** (LLM dựa
vào lesson context); không còn fallback đổ thẳng text tài liệu.

---

## 5. Còn lại (tùy chọn, chưa làm)

- **Nối `schema.py` đầy đủ** (dùng `ChunkMetadata`/`VectorMetadata`, thêm `page`/`section`/traceability) — hiện mới theo "từ vựng" `ContentType`, chưa theo "khung class".
- **Tinh chỉnh thêm luật content_type** với nhiều bài SGK hơn; xử lý "BÀI TẬP" nằm trong `<figure>`, chunk rác quá ngắn.
- **Giới hạn OCR**: số mũ/chỉ số (`10⁻²⁷`, `H₂O`) vẫn bị làm phẳng; icon SGK đọc thành rác.
- **Parent-document retrieval** (dùng `parent_chunk_id` trong `schema.py`) nếu cần ngữ cảnh rộng hơn.
- Cập nhật `docs/RAG.md` (còn nhắc `embed_texts`/SentenceTransformer — đã lệch thực tế).
- Chạy thử **end-to-end** generate 1 giáo án 5512 với RAG bật.
