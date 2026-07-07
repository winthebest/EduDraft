# Slide Studio — Tổng quan (Overview)

> Sinh **kịch bản slide bài giảng** từ giáo án đã duyệt: biến đổi SƯ PHẠM (không copy chữ giáo án vào slide), xuất Markdown/prompt dán được để dựng bộ slide HTML.

**Nguồn code:** `src/services/slides.py` · `src/api/lesson/slides.py` · frontend Slide Studio *(gated qua `flags.js`, đang rework present/export)*

---

## Tóm tắt (Executive Summary)

Sau khi có giáo án, giáo viên vẫn phải tự dựng slide — tốn thời gian và dễ **bê nguyên chữ giáo án lên slide** (sai nguyên tắc trình chiếu). Slide Studio nhận `context` + `draft` giáo án, nhờ LLM sinh **slide plan** (kịch bản: tiêu đề slide, bullet cô đọng, gợi ý hình/hoạt động) theo hướng **chuyển đổi sư phạm** — tóm ý, đặt câu hỏi dẫn dắt, tách hoạt động — rồi xuất ra **Markdown** (dựng reveal.js) hoặc **prompt dán-được** cho công cụ AI tạo slide.

Có **mock fallback** khi LLM lỗi/không key (`mock_slide_plan`) để luôn ra được bộ khung slide.

## Mục tiêu (Goals)

- Sinh slide plan **cô đọng, không copy** nguyên văn giáo án.
- Xuất **Markdown** (reveal.js) + **prompt** (dán vào công cụ AI slide) từ cùng 1 plan.
- **Tái dùng plan** đã lưu (mở lại tức thì); `force=true` để "Tạo lại" bằng LLM.
- Fallback mock để không phụ thuộc LLM.

### Non-goals

- KHÔNG render slide đẹp cuối cùng ở backend — backend sinh *kịch bản*; render do frontend (reveal.js) / công cụ ngoài.
- KHÔNG thay giáo án — slide là dẫn xuất, giáo án vẫn là nguồn chân lý.

## Kiến trúc

```
context + draft(giáo án) ─▶ generate_slide_plan (LLM, ép JSON)
                                │ chuyển đổi sư phạm: tóm ý, câu hỏi dẫn, tách hoạt động
                                │ lỗi/không key ─▶ mock_slide_plan
                                ▼
                          slide plan (JSON: [slide{title, bullets, note, visual?}])
                                ├─ to_markdown(context, plan)  ─▶ reveal.js
                                └─ to_prompt(context, plan)    ─▶ dán công cụ AI slide
```

Plan được cache theo project (mở lại nhanh); `force=true` bỏ cache, gọi LLM lại.

## Slide plan schema (rút gọn)

```
plan { slides: [ { title, bullets[], note?, visual?, activity? } ], meta{...} }
```

`_bullets_from_text` giới hạn số bullet/slide (mặc định ≤4) để slide không quá tải chữ.

## Tích hợp

- API `POST /api/v1/projects/{id}/slide-plan[?force=true]` → trả plan (tái dùng hoặc sinh mới).
- Frontend Slide Studio: registry template + các mức AI; **hiện gated qua `flags.js`** (ẩn cho beta), đang rework: present overlay (reveal.js) + inline export HTML.

## Guardrails

- Không copy nguyên văn giáo án (ràng buộc trong prompt `_task()`).
- Mock fallback hợp lệ khi LLM lỗi.
- Tái dùng plan (không gọi LLM thừa) — tiết kiệm cost.

## Identified Gaps — Defer post-MVP

- Present mode reveal.js + export HTML inline (increment 2) — đang làm.
- Đồng bộ khi giáo án đổi sau khi đã sinh slide (hiện phải `force` tạo lại).
- Chuẩn hóa registry template + 3 mức AI cho ổn định trước khi mở khỏi flag beta.

## CHANGELOG

### v2.0
- Tách `to_markdown` (reveal.js) và `to_prompt` (dán công cụ AI) từ cùng 1 plan.
- Cache plan theo project + `force` tạo lại.

### v1.0
- Sinh slide plan + mock; increment 1 (build pass).
