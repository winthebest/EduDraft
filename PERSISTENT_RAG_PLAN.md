# Kế hoạch nâng RAG: Ephemeral → Persistent (Kho SGK tái dùng)

> Mục tiêu: OCR + chunk + embed **một lần / tài liệu**, lưu **vĩnh viễn**, để **bài giáo án sau tái dùng chunk cũ** mà không phải nạp lại. Tách hẳn bước **Ingest** khỏi bước **Generate**.

---

## 1. Bối cảnh & lý do

- App sinh giáo án CV 5512 từ SGK. Mỗi bài hiện = 1 file PDF (~5–6 trang OCR ghép).
- **Hiện trạng RAG = ephemeral**: `retriever.retrieve_sources` chunk lại tài liệu mỗi request, upsert Chroma với `scope_id` riêng của request, rồi **chỉ query trong scope đó** (`scope_id` + `allowed_ids`). → Chunk cũ **không được tái dùng**.
- Hệ quả: đang trả **chi phí phức tạp của RAG** (classify, bucket, embedding) **mà không có lợi ích tái dùng** → "kẹt giữa".
- Định hướng: xây **kho SGK dùng chung** — ingest 1 lần, mọi bài sau retrieve từ kho.

---

## 2. Hiện trạng vs Đích

| Khía cạnh | Hiện tại (ephemeral) | Đích (persistent) |
|---|---|---|
| Thời điểm chunk/embed | Mỗi lần `/generate` | **1 lần khi ingest tài liệu** |
| Phạm vi retrieve | `scope_id` của riêng file vừa upload | **Cả corpus**, lọc theo metadata (bộ sách/khối/bài) |
| Tái dùng chunk cũ | ❌ Không | ✅ Có |
| Nạp trùng | Chunk lại mỗi lần | ✅ Dedup, bỏ qua nếu đã nạp |
| Metadata | `content_type` + heading | + `subject/grade/textbook/lesson_no/(page)` để lọc |
| Embedding model | Có thể đổi tùy ý | **Khóa cố định** (đổi = re-embed toàn bộ) |
| OCR | Mỗi lần generate (nếu chưa có doc) | 1 lần khi ingest |

---

## 3. Quyết định cần CHỐT trước khi code

| # | Quyết định | Khuyến nghị |
|---|---|---|
| Q1 | **Embedding model cố định** (lock-in: đổi sau = re-embed hết) | **ĐÃ CHỐT: Voyage-4** (API, 1024 chiều). Bỏ phương án bge-m3 local để image prod không kéo torch/CUDA. Ghi vào config + tên collection (`_voyage_1024`) |
| Q2 | **Phạm vi retrieve** cho 1 bài mới | Lọc theo **`textbook_series` + `grade` + (chương/`lesson_no` lân cận)** — tránh kéo nhầm nội dung bài khác |
| Q3 | **Trigger ingest** | Bước **riêng** (`POST /documents/ingest`), không nhét vào `/generate`. Upload → ingest async/blocking → đánh dấu `embedded` |
| Q4 | **Giữ ephemeral mode song song?** | Có — cờ cho tài liệu user tự upload dùng-1-lần (không vào kho chung) |
| Q5 | **Đơn vị dedup** | Hash nội dung file (hoặc `doc_id` ổn định) → đã ingest thì bỏ qua |

> ⚠️ Q1 quan trọng nhất: corpus lớn + cố định → **chọn embedding kỹ ngay**, đổi về sau rất tốn.

---

## 4. Thiết kế đích

### 4.1. Tách 2 luồng

```
LUỒNG INGEST (1 lần / tài liệu)
  upload PDF → OCR (extract_pdf_smart) → clean nhiễu → chunk (gắn content_type
  + metadata: subject/grade/textbook/lesson_no) → embed → upsert Chroma (KHÔNG scope_id)
  → đánh dấu status: embedded

LUỒNG GENERATE (mỗi bài)
  context bài → retrieve TỪ KHO (query_chunks + where-filter metadata, KHÔNG allowed_ids)
  → 4 bucket → nguồn → Call 1 (+ few-shot) → ... → export
```

### 4.2. Metadata chunk (mở rộng)

Tận dụng taxonomy trong `schema.py` (mồ côi) cho phần **metadata lọc** (KHÔNG nối cả khung):
```
content_type   (đã có)
subject        (vd "chemistry")
grade          (vd 10)
textbook_series(vd "CanhDieu")
lesson_no      (vd 13)            ← để lọc theo bài/chương
source_file, heading, chunk_index (đã có)
page_start/end (nếu giữ được từ OCR — tùy chọn)
```

---

## 5. Thay đổi theo file/module

| File | Thay đổi |
|---|---|
| `src/services/ingest.py` | Thêm `clean_ocr_text()` (tái dùng bộ lọc nhiễu trong `chunking.py`); hàm/endpoint ingest pipeline (OCR→clean→chunk→embed→store) |
| `src/rag/chunking.py` | Cho `chunk_documents` nhận thêm metadata tài liệu (subject/grade/textbook/lesson_no) để gắn vào mỗi chunk; (tùy) fix **xử lý bảng** (giữ bảng nguyên khối, lọc rác `<td>`) |
| `src/rag/vector_store.py` | `upsert_chunks`: cho phép **không scope_id** (persistent); `_build_where`/`query_chunks`: filter theo metadata corpus (subject/grade/textbook/lesson_no) thay cho `allowed_ids` |
| `src/rag/retriever.py` | `retrieve_sources`: thêm **chế độ persistent** — query cả kho với where-filter; giữ ephemeral làm tùy chọn |
| `src/api/document_routes.py` | Endpoint `POST /.../ingest` (ingest 1 tài liệu vào kho) + trạng thái |
| `src/storage/db_models.py` + `repositories.py` | Theo dõi tài liệu đã ingest (status `uploaded/ocr_done/chunked/embedded/failed`) + dedup |
| `src/config.py` | Khóa `embedding_dimension`; tên collection gắn embedding (`_voyage_1024`). Đường local đã bỏ. |
| `src/api/lesson_routes.py` | `/generate`: retrieve từ kho (persistent) thay vì re-chunk document của project |

---

## 6. Lộ trình theo Phase (làm tăng dần, mỗi phase có test)

### Phase 0 — Chốt quyết định (Q1–Q5) ✅ ĐÃ CHỐT
- [x] Q1 Embedding: **Voyage-4 (API), 1024 chiều** (lock-in). ĐÃ ĐỔI QUYẾT ĐỊNH từ bge-m3 local sang all-in Voyage — bỏ sentence-transformers/torch để image prod nhẹ, tránh OOM 512MB Render free. Cần VOYAGE_API_KEY.
- [x] Q2 Phạm vi retrieve: **bộ sách + khối + bài lân cận**.
- [x] Q3 Ingest: **endpoint riêng**.
- [x] Q4: ~~giữ cả 2 chế độ~~ → **ĐẢO QUYẾT ĐỊNH (23/6/2026): BỎ HẲN EPHEMERAL.** Gỡ cặp `scope_id`/`allowed_ids`.
- [x] **PHẠM VI CHỐT (23/6/2026): chỉ làm MỨC 1 — persistent cache per-project.** Flow thật vẫn là giáo viên upload 1 PDF/bài đang soạn → kho không có "bài liên quan" để kéo. **GÁC LẠI Mức 2** (kho SGK dựng sẵn + cross-lesson + phân cấp Chủ đề/Chương) cho tới khi có khâu nạp sẵn cả bộ sách. Lọc retrieve = `project_id` (không metadata phân cấp).
- [x] Q5: **dedup theo hash nội dung file**.

### Phase 1 — Ingest tách riêng + metadata
- [x] `clean_ocr_text()` (bỏ quảng cáo, tag figure, comment trang, marker lỗi) — `rag/chunking.py`.
- [x] Cô lập collection theo embedding (`resolved_collection_name` = `..._voyage_<dim>`) — đổi số chiều thì đổi tên, tránh dimension mismatch.
- [x] Embedding: all-in **Voyage-4** (đường local đã bỏ; không còn bước tải bge-m3 ~2GB).
- [ ] `chunk_documents` gắn metadata subject/grade/textbook/lesson_no (thực ra đã propagate qua `doc.metadata`; chỉ cần ingest set metadata) — **gác cùng Mức 2** (metadata phân cấp chỉ cần khi cross-lesson).
- [x] Pipeline ingest: chunk → embed → upsert (không scope_id) — `retrieval.ingest_project` wrap `ensure_ingested`. (OCR vẫn ở bước upload riêng, không lặp lại khi ingest.)
- [x] Endpoint `POST /projects/{id}/documents/ingest` + lưu status — chạy `run_in_threadpool`, `Document.status=embedded`, lỗi→`failed`+502. Thêm `GET /projects/{id}/documents` để FE hiện status.
- [x] Test: `test_api/test_ingest.py` (ingest→embedded+chunk_count, rỗng→400, lỗi→failed+502, idempotent) + `test_retrieval_ingest.py` (gọi ensure_ingested toàn bộ docs + đếm chunk).

### Phase 2 — Persistent cache per-project (MỨC 1, BỎ EPHEMERAL) ✅ ĐÃ CODE (100 test xanh)
- [x] `vector_store`: bỏ `scope_id`+`allowed_ids`; lọc bằng `project_id` (`is not None` để giữ project 0) + `content_types`. Thêm `existing_chunk_ids(project_id)` + `delete_chunks(ids)` cho guard.
- [x] `retriever.ensure_ingested(documents, *, project_id)`: chunk → **so với store** (`existing_chunk_ids`) → embed chunk THIẾU, dọn chunk THỪA (id đổi do sửa nội dung). Dedup theo **stable_chunk_id có sẵn trong store** (không cần content_hash riêng) → tự lành sau cache nguội. Bỏ `retrieve_from_chunks`/`_scope_id`/`_coerce_chunk`.
- [x] `retrieve_sources(context, *, project_id, top_k)` chỉ query 4 bucket theo `project_id` (không re-chunk/upsert).
- [x] `retrieval.retrieve_documents`: derive `project_id` từ documents → `ensure_ingested` (guard lazy) → `retrieve_sources`. Thiếu project_id → trả [].
- [x] `lesson_routes` (generate/regen/phieu): documents dict mang `project_id`.
- [x] Test: dọn test scope; thêm `test_persistent_cache.py` (embed-1-lần / skip khi đã có / dọn chunk thừa) + adapter ingest-once.

**Khác thiết kế ban đầu (cố ý, gọn hơn):** ingest đặt ở **guard lazy trước retrieve** (không phải lúc `create_document`) → tự lành sau khi Chroma nguội trên Render free; dedup dựa **sự tồn tại thật trong store** thay vì cờ DB → **chưa cần** `Document.status`/`content_hash`.

- [x] Xóa project → dọn chunk: `vector_store.delete_project_chunks(project_id)` + `retrieval.purge_project` (nuốt lỗi) gọi trong route `DELETE /{id}`.

**CÒN LẠI (ngoài Mức 1):** ~~`Document.status` để hiển thị~~ (XONG, Phase 1/3); ~~đường B = pgvector~~ **(XONG)** — backend switch `VECTOR_BACKEND=chroma|pgvector`: dispatcher `vector_store` uỷ quyền `vector_store_chroma` (dev/test) / `vector_store_pg` (Postgres/Supabase, cache **sống qua restart**). Adapter pgvector dùng psycopg2 + `::vector` (không thêm dep), bảng `rag_chunks` + index HNSW cosine; prod đặt `VECTOR_BACKEND=pgvector` (render.yaml). Test integration gated `PGVECTOR_TEST_URL` (verify với `pgvector/pgvector:pg16`). docker-compose đổi sang image pgvector.

> **Mức 2 (GÁC LẠI):** kho SGK dựng sẵn + cross-lesson retrieve. Khi làm: thêm `chu_de`/`chuong`/`textbook_series` vào schema, filter "cùng chương → fallback cùng chủ đề" (KHÔNG lesson_no±1).

### Phase 3 — Dedup + trạng thái
- [x] Hash/định danh tài liệu — `Document.content_hash` (sha256) ghi lúc embed; dedup chunk đã đảm bảo bởi `ensure_ingested` (stable_chunk_id → không nhân đôi). *Tối ưu sau (tùy chọn):* dùng hash để bỏ qua cả bước chunk khi nội dung không đổi.
- [x] Trạng thái `embedded` hiển thị (`GET /documents` trả status); ingest lỗi → `failed` + 502 báo người dùng.
- [x] Test: ingest gọi 2 lần idempotent (status giữ embedded) + `test_persistent_cache.py` (embed-1-lần) đảm bảo không nhân đôi chunk.

### Phase 4 — Chất lượng (tùy chọn, sau khi kho chạy)
- [ ] Fix chunking **bảng** (giữ nguyên khối + lọc `<td>` rác).
- [ ] Tinh chỉnh `classify_content_type` (giảm core_knowledge nuốt ~63%).
- [ ] (Riêng) Web-search học liệu ngoài ở `generate_materials` (KHÔNG dùng RAG — tool Tavily/SerpAPI).

---

## 7. Rủi ro & lưu ý

- **Embedding lock-in**: đổi model sau khi đã lưu = re-embed toàn bộ kho (lệch dimension). → chốt Q1 kỹ.
- **Scope retrieve quá rộng**: corpus lớn mà không lọc → kéo nhầm nội dung bài khác. → filter metadata bắt buộc (Q2).
- **Chất lượng phụ thuộc embedding mạnh hơn**: corpus lớn = nhiều "đối thủ" khi rank → cần model tốt (Voyage/bge-m3).
- **OCR cost**: trả 1 lần khi ingest (rẻ hơn re-OCR mỗi generate).
- **Bảng OCR vụn**: vẫn là nguồn nhiễu trong kho → nên fix ở Phase 4.
- **Voyage/embedding API 429**: ingest nhiều file 1 lúc dễ chạm quota → ingest có retry/throttle.

---

## 8. Tiêu chí hoàn thành (Definition of Done)

1. Ingest 1 tài liệu SGK → chunk + metadata vào kho, đánh dấu `embedded`.
2. Sinh giáo án **bài mới** → retrieve được chunk từ **tài liệu đã ingest trước đó** (không cần upload lại).
3. Ingest trùng → không nhân đôi chunk.
4. Retrieve lọc đúng phạm vi (không kéo nhầm bài khác bộ sách/khối).
5. Test xanh cho Phase 1–3.

---

## 9. Ngoài phạm vi (không làm ở đây)

- **Web search học liệu** (video/mô phỏng/bài tập ngoài) = tool riêng (Tavily/SerpAPI), **không thuộc RAG** — làm độc lập.
- Nối cả khung `schema.py` vào DB (chỉ lấy phần taxonomy/metadata cần).

---

_Tạo bởi quá trình rà soát flow RAG hiện tại. Bắt đầu từ **Phase 0** (chốt Q1–Q5) trước khi code Phase 1._
