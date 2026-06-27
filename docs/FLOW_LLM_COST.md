# Quá trình chạy & chi phí LLM — 2 chế độ sinh giáo án

Tài liệu mô tả chính xác **luồng chạy**, **mỗi bước gọi LLM ra sao**, và **độ tốn kém**
của 2 chế độ sinh giáo án hiện có:

1. **Sinh nhanh toàn bộ (one-shot)** — `POST /projects/{id}/generate` → LangGraph `run_generator`.
2. **Soạn theo từng bước (flow 10 bước có duyệt giữa chừng)** — chuỗi endpoint riêng theo `STAGE_ORDER`.

> Model đang dùng: **Alibaba Qwen** (OpenAI-compatible).
> `GENERATOR_MODEL` = `qwen-max`/`qwen-plus` (core/skeleton/field/phiếu) — gọi tắt **"Pro"** (model mạnh, đắt);
> `MATERIALS_MODEL` / `QUIZ_MODEL` / `CLASSIFY_MODEL` = `qwen-plus`/`qwen-turbo` (học liệu/quiz/đề xuất) — gọi tắt **"Flash"** (rẻ ~1 bậc).
> → **đặt việc gì lên model "Pro" quyết định phần lớn chi phí.** (Bảng dưới dùng "pro/flash" làm nhãn tầng đắt/rẻ.)

---

## A. Cơ chế gọi LLM dùng chung (`src/services/llm.py`)

Mọi lần sinh nội dung đều đi qua `call_json(system, user, model, max_retries=2)`:

- 1 lần gọi = `llm.invoke()` (1 SystemMessage + 1 HumanMessage) → ép parse JSON.
- **Retry tới `max_retries=2` → tối đa 3 lần thử/1 call.** Lỗi *transient* (429 rate-limit,
  503 overloaded, quota…) → **backoff tăng dần 2s → 4s → 8s** rồi thử lại. Lỗi khác
  (parse JSON) → thử lại ngay.
- Không có key thật → ném `LLMError` ngay (caller rơi mock demo).
- ⇒ **Một call "logic" trong bảng dưới có thể là 1–3 request thật** khi gặp 429/503,
  cộng độ trễ backoff. Đây là chỗ chi phí/độ trễ phình lúc nhà cung cấp quá tải.

Lớp `generator._llm_json` bọc thêm 2 nhánh fallback: chưa-có-key → nội dung mẫu;
có-key-mà-lỗi → thường trả **rỗng** (không nội dung giả) trừ core/skeleton (trả mock vì là
khung gốc).

RAG (`retrieve_documents`) **không phải** call LLM chat: nó embed bằng **Voyage AI**
(`voyage-4`). Tài liệu được chunk+embed **một lần** (`ensure_ingested`, cache persistent),
các lần sau chỉ embed **câu query** (nhỏ, rẻ). Mỗi endpoint có sinh đều gọi retrieve trước.

---

## B. Chế độ 1 — Sinh nhanh toàn bộ (`/generate` → LangGraph)

Graph: `validate → [retrieve] → core → (safety_gate) → extras → merge → checklist → (regen↺) → END`

| Node | Gọi LLM? | Model | Ghi chú |
|------|----------|-------|---------|
| validate | ❌ | — | Chuẩn hóa context |
| retrieve | ❌ (Voyage) | — | Chỉ chạy khi có tài liệu nguồn; embed query |
| **core** | ✅ **1 call** | **pro** | `generate_core`: prompt NẶNG nhất — sinh cả procedure chi tiết (4 bước tổ chức) + phiếu học tập + materials + safety + differentiation (~8k ký tự out) |
| safety_gate | ❌ | — | Bài thí nghiệm thiếu `safety_notes` → **lặp lại core** (tối đa `core_attempts < 2`, tức tối đa +1 call pro) |
| **extras** | ✅ **1 call** | **flash** | `generate_extras`: GỘP học liệu (slide+homework) + quiz vào 1 request (trước kia 2 call song song → hay 429) |
| merge | ❌ | — | Ghép draft, xóa phiếu ở hoạt động Khởi động |
| checklist | ❌ | — | Rule-based |
| **regen** | ✅ **tới 3 call/vòng** | pro + flash + flash | Nếu checklist còn lỗi sửa được & `regen_count < max_regenerate=2`: sinh lại từng nhóm fail — core(pro) và/hoặc materials(flash) và/hoặc quiz(flash), **tách riêng** (không gộp). Lặp tối đa 2 vòng |

**Số call LLM:**
- **Happy path: 2 call** = 1× core (pro) + 1× extras (flash).
- Có nhánh an toàn lặp: +1 core (pro).
- Có regen: mỗi vòng tới +3 call; tối đa 2 vòng.
- **Trần lý thuyết ≈ 2 + 1 + 2×3 = 9 call "logic"**, và mỗi call ×(tối đa 3 lần thử) khi 429/503.

**Vì sao chế độ này hay 429/503:** dồn **1 call Pro rất nặng** + (có thể) regen Pro **liên tiếp,
sát nhau** trong 1 request HTTP → đụng trần rate/phút của free tier. Backoff giúp nhưng vẫn
có thể thua nếu regen kích hoạt. Đây là một lý do flow từng-bước ra đời (rải tải).

---

## C. Chế độ 2 — Soạn theo từng bước (flow 10 bước)

`STAGE_ORDER = info → skeleton → proposed → configured → generated → synced → checked → exported`

| Bước | Endpoint | Gọi LLM? | Model | Số call |
|------|----------|----------|-------|---------|
| 1. info | tạo/sửa project | ❌ | — | 0 |
| 2. skeleton | `POST /generate-skeleton` | ✅ | **pro** | **1** — chỉ KHUNG: mục tiêu + tiến trình (muc_tieu/noi_dung/san_pham) + materials dự kiến. **KHÔNG** phiếu, **KHÔNG** tổ chức chi tiết, **KHÔNG** quiz → prompt nhẹ hơn `core` nhiều |
| 3. proposed | `POST /propose-materials` | ✅ | **flash** | **1** — chỉ ĐỀ XUẤT loại học liệu/hoạt động, không sinh nội dung |
| 4. configured | `PUT /selections` | ❌ | — | 0 — GV chọn + cấu hình |
| 6. generated | `POST /generate-materials` | ✅ | **flash** | **N** — N = số học liệu GV đã chọn (mỗi học liệu 1 call sinh bản HS + bản GV). Vòng lặp tuần tự trong threadpool |
| 7. duyệt | `…/approve` / `…/regenerate` | ❌ / ✅ | — / flash | approve: 0; mỗi lần sinh lại 1 học liệu: 1 (flash) |
| 8. synced | `POST /sync` | ❌ | — | 0 — `assemble_giaoan` rule-based |
| 9. checked | `POST /precheck` | ❌ | — | 0 — rule-based |
| 10. exported | `GET /export-bundle.zip` | ❌ | — | 0 — dựng .docx + zip |

Tiện ích editor (gọi khi GV bấm, ngoài thứ tự stage):
- `POST /regenerate-field` → `generate_field` — 1 call **pro** (sinh lại 1 cột).
- `POST /generate-phieu` → `generate_phieu` — 1 call **pro** (sinh phiếu 1 hoạt động).

**Số call LLM (đường cơ bản):** `1 (skeleton, pro) + 1 (propose, flash) + N (materials, flash)`.
Với N ≈ 4–8 học liệu chọn lọc → **~6–10 call**, nhưng:
- Chỉ **1 call duy nhất chạy Pro** (skeleton, lại còn nhẹ hơn core one-shot).
- Phần còn lại là **Flash (rẻ ~1 bậc)** và **rải ra theo thao tác người dùng** (mỗi bước
  cách nhau vài giây/phút) → gần như không bao giờ dồn cụm → **né 429/503**.

---

## D. So sánh chi phí

| Tiêu chí | One-shot `/generate` | Flow từng bước |
|----------|----------------------|----------------|
| Số call Pro (đắt) | 1 core nặng **+ tới 3 regen Pro** | **1 skeleton (nhẹ hơn core)** |
| Số call Flash (rẻ) | 1 extras (+ tới 2 regen) | 1 propose + N materials (+ sinh lại lẻ) |
| Tổng call (cơ bản) | **2** | ~6–10 |
| Phân bố theo thời gian | Dồn cụm trong 1 request | Rải theo thao tác GV |
| Nguy cơ 429/503 | **Cao** (Pro nặng + regen dồn) | **Thấp** (rải + đa số Flash) |
| Token in/out mỗi call | Lớn (1 prompt khổng lồ) | Nhỏ–vừa từng call |
| Trải nghiệm khi lỗi | Hỏng cả mẻ → sinh lại từ đầu | Hỏng đúng 1 bước → sinh lại đúng bước đó |

**Kết luận chi phí:**
- Về **số token tổng**, hai chế độ xấp xỉ nhau (cùng sinh ra một giáo án + học liệu).
- Về **tiền thực trả**, flow từng bước thường **rẻ hơn**: chỉ 1 call Pro (và nhẹ), phần
  nội dung nặng đẩy sang **Flash**; one-shot đặt toàn bộ core lên **Pro** và **nhân đôi/ba
  khi regen**.
- Về **độ ổn định/độ trễ**, flow từng bước thắng rõ: rải request → ít 429/503 → ít backoff
  → ít lần thử lại lãng phí (mỗi 429 có thể đốt 2–3 lần thử × token input).

**Chi phí ẩn cần nhớ:**
- Mỗi call có thể ×3 request khi 429/503 (backoff 2/4/8s) — đốt thêm token input + thời gian.
- RAG: ingest embed **một lần/project** (Voyage), sau đó mỗi bước chỉ embed query (rẻ). Flow
  từng bước gọi retrieve nhiều bước hơn → nhiều query embedding nhỏ hơn (chi phí không đáng kể).
- Vision/OCR (`VISION_MODEL`, mặc định `qwen-vl-max`) chỉ chạy lúc nạp tài liệu scan, không nằm trong 2 luồng sinh trên.
