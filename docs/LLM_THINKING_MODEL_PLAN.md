# Kế hoạch dùng Qwen3 thinking (`qwen3-235b-a22b-thinking-2507`)

> Ghi chú phân tích + phương án tích hợp model **thinking** của Alibaba (DashScope) vào EduDraft.
> Cập nhật: 2026-06-30.

---

## 1. Mục tiêu

Dùng model **`qwen3-235b-a22b-thinking-2507`** (Alibaba Qwen3, bản *thinking* — reasoning)
cho app, nhiều khả năng là cho **cổng gác khung** (`review_skeleton`, ca 3 & 4: nội dung
lạc đề / vô nghĩa / thô tục).

## 2. Vướng mắc kỹ thuật — KHÔNG drop-in được

`qwen3-235b-a22b-thinking-2507` là **model thinking chuyên biệt** của DashScope, đụng thẳng
vào code hiện tại:

1. **Bắt buộc `stream=True`.** DashScope chỉ cho model thinking (qwen3-*-thinking, QwQ) chạy
   **streaming**. Nhưng `call_json` đang gọi **non-streaming** (`llm.invoke`, `src/services/llm.py:214`).
   → DashScope trả lỗi *"only supports stream mode"* → retry → `LLMError` → **rơi mock** (core)
   / **fail-open** (review). Tức đặt env xong là **gãy ngầm**.
2. **Thinking luôn bật + latency cao.** Bản 235B thinking nhả rất nhiều token suy luận → chậm
   hơn nhiều (model pro đã 40–60s cho core). Không thể tắt bằng `LLM_DISABLE_THINKING` (đây là
   bản thinking-only).

> Nếu chỉ muốn Qwen3 235B mạnh mà KHÔNG vướng streaming/latency → dùng bản **instruct**
> `qwen3-235b-a22b-instruct-2507` (non-thinking) là **drop-in**, không sửa code.

## 3. Bản đồ LLM hiện tại (mọi call đi qua `call_json` → `llm.invoke`, non-streaming)

| Biến env | Các bước dùng |
|---|---|
| **`CORE_MODEL`** | `generate_core` — "Sinh nhanh toàn bộ" (one-shot) |
| **`GENERATOR_MODEL`** | `generate_skeleton` (Bước 2 khung) · `review_skeleton` (cổng gác) · `enrich_to_chuc` (Bước 8 viết d) Tổ chức) · `generate_phieu` · `generate_phan_cap` · `generate_field` (regen 1 cột) · LLM judge chấm chất lượng (`evaluator.py`) |
| **`MATERIALS_MODEL`** | `propose_materials` (Bước 3) · `generate_material` (Bước 6) · `generate_materials`/`generate_extras` (Call 2) · `generate_slide_plan` (Tạo slide) |
| **`QUIZ_MODEL`** | `generate_quiz` (Call 3) |
| **`VISION_MODEL`** | `call_vision` — OCR PDF scan (FR-02), cũng non-streaming |

Quy tắc fallback: biến trống → `GENERATOR_MODEL` → `DEFAULT_MODEL`.
(Định nghĩa ở `src/config.py:160-187`.)

**Lưu ý quan trọng:** `GENERATOR_MODEL` đang **dùng chung bởi ~7 bước**, không riêng cổng review.
Nếu đặt `GENERATOR_MODEL=...-thinking` thì khung + viết d) + phiếu + phân cấp + regen + LLM-judge
cũng nhảy sang thinking → **chậm toàn bộ**.

## 4. Các hướng

- **A. Bản instruct (khuyến nghị nếu chỉ cần mạnh):** `qwen3-235b-a22b-instruct-2507` — chạy
  non-streaming bình thường, chỉ đặt env + restart, **không sửa code**. Nhanh hơn nhiều.
- **B. Giữ đúng bản thinking:** thêm nhánh **streaming** vào `call_json` để DashScope chấp nhận.
  Nên giới hạn phạm vi (đừng cho core — latency thảm).
- **C. Cả hai:** instruct cho sinh nội dung (nhanh) + thinking cho cổng review (chuẩn). = làm B
  nhưng tách model riêng cho review.

## 5. Phương án B (chi tiết) — thinking CHỈ cho cổng review

Gồm 2 phần code:

- **(a) Streaming opt-in trong `call_json`** (`src/services/llm.py`): tự nhận diện model thinking
  (tên chứa `thinking` / `qwq`) → dùng `llm.stream()`, gom `content`, bỏ `reasoning_content`,
  rồi `_extract_json` như cũ. Model non-thinking giữ nguyên `invoke` → **các bước khác KHÔNG đổi**.
- **(b) Tách biến model riêng cho review:** thêm `REVIEW_MODEL` / `resolved_review_model` ở
  `src/config.py`, sửa `review_skeleton` (`src/services/generator.py`) dùng `resolved_review_model`
  thay vì `resolved_generator_model` → **chỉ cổng gác** chạy thinking, mọi bước sinh nội dung khác
  vẫn nhanh trên instruct.

### Cấu hình `.env` đề xuất (hướng C qua B)

```dotenv
# OPENAI_BASE_URL trỏ DashScope (quốc tế hoặc TQ):
#   https://dashscope-intl.aliyuncs.com/compatible-mode/v1
#   https://dashscope.aliyuncs.com/compatible-mode/v1
DEFAULT_MODEL=qwen3-235b-a22b-instruct-2507     # mọi bước sinh nội dung (nhanh, non-stream)
REVIEW_MODEL=qwen3-235b-a22b-thinking-2507      # CHỈ cổng gác review_skeleton (streaming, suy luận)
```

> Sau khi đổi `.env` phải **restart** tiến trình (settings đọc 1 lần lúc khởi động).

## 6. Quyết định còn mở

1. Phạm vi thinking: **chỉ cổng review** (tách `REVIEW_MODEL`) hay **cả `GENERATOR_MODEL`**?
2. Cổng review khi LLM hỏng: **fail-open** (đang vậy — không chặn người hợp lệ) hay **fail-closed**
   (chặn luôn để chống phá hoại)?

## 7. Tham chiếu code

- `src/services/llm.py` — `get_llm` (build ChatOpenAI), `call_json` (non-streaming `invoke`), `call_vision`.
- `src/config.py:160-187` — `resolved_*_model` (định tuyến model theo tác vụ).
- `src/services/generator.py` — toàn bộ call sinh nội dung + `review_skeleton`.
- `src/services/evaluator.py:428` — LLM judge chấm chất lượng.
- `src/api/lesson/flow.py` — endpoint `POST /projects/{id}/review-skeleton`.
