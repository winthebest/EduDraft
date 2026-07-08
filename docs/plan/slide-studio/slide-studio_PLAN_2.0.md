# PLAN_2.0.md — Slide Studio

> Kế hoạch triển khai sinh slide plan từ giáo án. Spec: [`slide-studio_SPEC_2.0.md`](slide-studio_SPEC_2.0.md).

## 1. Tech Stack

| Thành phần | Lựa chọn | Ghi chú |
|---|---|---|
| Sinh plan | LLM ép JSON (`services/llm.call_json`) | provider Qwen; mock fallback |
| Xuất | `to_markdown` (reveal.js) / `to_prompt` | cùng 1 plan |
| Frontend | React + reveal.js *(present)* | gated qua `flags.js` |

## 2. Environment Variables

```bash
# Dùng chung cấu hình LLM (OPENAI_API_KEY / OPENAI_BASE_URL / LLM_MODEL)
# Không có key -> mock_slide_plan (bộ khung slide mẫu)
SLIDES_ENABLED=false     # cờ FE (flags.js) — ẩn Slide Studio trong beta
```

## 3. Data / Cache

- Plan cache theo `project_id` (mở lại tức thì).
- `force=true` → bỏ cache, gọi LLM sinh lại.

## 4. Project Structure

```
src/services/slides.py
├── generate_slide_plan(context, draft) -> (plan, used_mock)   # LLM + fallback
├── to_markdown(context, plan)          # -> reveal.js
├── to_prompt(context, plan)            # -> dán công cụ AI slide
├── _bullets_from_text(text, limit=4)   # cô đọng bullet
└── mock_slide_plan(context, draft)     # fallback
src/api/lesson/slides.py                # POST /projects/{id}/slide-plan
frontend/  (Slide Studio — gated flags.js, đang rework present/export)
```

## 5. API Endpoint

`POST /api/v1/projects/{id}/slide-plan[?force=true]` → slide plan (JSON). `force=false` tái dùng plan đã lưu.

## 6. Implementation Phases

### Phase 1 — Sinh slide plan + mock
`generate_slide_plan`: prompt chuyển đổi sư phạm (không copy giáo án); ép JSON; `mock_slide_plan` khi lỗi.

### Phase 2 — Xuất Markdown + prompt
`to_markdown` (reveal.js) và `to_prompt` (dán công cụ AI) từ cùng plan; `_bullets_from_text` cô đọng.

### Phase 3 — Cache + tái dùng
Lưu plan theo project; `force` tạo lại.

### Phase 4 — Present + export *(post-MVP, increment 2)*
Overlay reveal.js trình chiếu + export HTML inline; registry template + 3 mức AI; mở khỏi flag beta khi ổn định.

## 7. Key Dependencies

```
# Backend: dùng chung stack LLM (langchain-openai)
# Frontend: reveal.js (present), registry template slide
```

## 8. Rủi ro & Giải pháp

| Rủi ro | Giải pháp |
|---|---|
| LLM copy nguyên văn giáo án | ràng buộc "chuyển đổi sư phạm" trong prompt |
| Slide quá tải chữ | `_bullets_from_text` giới hạn ≤4 bullet/slide |
| LLM lỗi/không key | `mock_slide_plan` |
| Feature chưa ổn định làm nhiễu beta | ẩn qua `flags.js` tới khi increment 2 xong |

## 9. Milestones

- **M1** — Sinh slide plan + mock (increment 1, build pass).
- **M2** — Xuất Markdown/prompt + cache.
- **M3** — Present reveal.js + export HTML (increment 2).
- **M4** — Mở khỏi flag beta.

## CHANGELOG

### v2.0 — to_markdown/to_prompt + cache + force
### v1.0 — slide plan + mock (increment 1)
