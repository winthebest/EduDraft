# PDF OCR & Content Validation — Tổng quan (Overview)

> Nhận tài liệu nguồn PDF (SGK/tham khảo) → trích text sạch (ưu tiên text-layer, fallback OCR) → **kiểm nội dung bằng LLM** (đúng môn Hóa? là bài nào?) để giáo viên rà trước khi làm nguồn RAG.

**Nguồn code:** `src/services/ingest.py` · `src/services/content_check.py` · `src/api/document_routes.py`

---

## Tóm tắt (Executive Summary)

Tài liệu nguồn của giáo viên rất đa dạng: PDF text sạch, PDF scan ảnh, và **PDF có text-layer HỎNG** (font subset thiếu ToUnicode → pypdf trả `/uniXXXX` và ký tự Cyrillic xáo trộn). Nếu đưa thẳng vào RAG, nội dung rác sẽ làm hỏng grounding.

`extract_pdf_smart` chọn engine **thông minh**: text-layer sạch → dùng luôn (nhanh, rẻ); scan ảnh HOẶC **text-layer hỏng (garble)** → rơi xuống **OCR** (Azure Document Intelligence hoặc vision Qwen) cho ra chữ sạch. Sau khi có text, `content_check` nhờ LLM phân loại (đúng Hóa? bài nào?) và **đối chiếu số bài tất định** từ chữ in — verdict **không chặn cứng**, chỉ cảnh báo mềm để giáo viên tự quyết.

## Mục tiêu (Goals)

- **Text sạch** bất kể loại PDF: text-layer tốt / scan / text-layer hỏng.
- **Không bịa**: trang không đọc được ghi `[không đọc được]`, không chế nội dung.
- **Kiểm nội dung** (subject gate + nhận diện bài) làm plan B cho giáo viên, không chặn upload.
- **Ổn định**: mọi lỗi (thiếu key, PDF hỏng) → degrade, không làm gãy bước upload.

### Non-goals

- KHÔNG chấm đúng/sai chuyên môn tài liệu — chỉ phân loại + cảnh báo.
- KHÔNG lưu DB ở bước trích (stateless): giáo viên rà text rồi mới lưu nguồn.

## Kiến trúc

```
PDF bytes ─▶ extract_pdf_text (pypdf)
                │ decode /uniXXXX + tính low_confidence
                │   low_confidence = 0 trang | avg_chars<40 | _looks_garbled(text)
                ▼
         low_confidence?
          ├─ không ─▶ dùng text-layer
          └─ có ────▶ extract_pdf_smart → OCR (thứ tự theo OCR_ENGINE)
                          ├─ Azure Document Intelligence (chuyên dụng, free F0 2 trang)
                          └─ vision Qwen (qwen-vl-max, render trang→ảnh, ≤15 trang)
                ▼
         text sạch ─▶ content_check.classify_source (LLM)
                          ├─ is_chemistry + confidence (subject gate)
                          ├─ detected_lesson (LLM đề xuất TÊN)
                          └─ SỐ bài: reconcile TẤT ĐỊNH từ chữ in (không để LLM đoán)
```

## Phát hiện text-layer hỏng (`_looks_garbled`)

Text-layer hỏng có **nhiều ký tự** (không bị bắt bởi ngưỡng 40 char/trang) nhưng là rác. Tín hiệu:
1. Nhiều token `/uniXXXX` (glyph name lộ ra) — ngưỡng ≥8.
2. Lẫn **Cyrillic** (`U+0400–04FF`) > 2% số chữ cái — tiếng Việt/Hóa không dùng Cyrillic (ký hiệu Hy Lạp α/Δ nằm dải khác, không dính nhầm).

`_decode_uni_glyphs` cứu phần chữ có dấu (`/uni1EE9`→"ứ") cho luồng degrade; phần font xáo (Cyrillic) chỉ OCR mới đọc được → ép `low_confidence` để rơi OCR.

## Kiểm số bài — đối chiếu tất định (`content_check`)

Vấn đề: để LLM **đoán** số bài từ kiến thức → nhấp nháy (lúc "Bài 2" lúc "Bài 10"). Giải pháp:
- Prompt **cấm LLM đoán số**; chỉ ghi "Bài N" nếu thấy in trong đoạn trích.
- `_reconcile_lesson`: quét vùng tiêu đề tìm số bài IN THỰC (bắt cả kiểu "Bài 5" và "5 BÀI" trang trí; loại số trang 3 chữ số; bỏ qua số chương). **Số in thực GHI ĐÈ số LLM đoán.** Không có số in → chỉ giữ tên chủ đề (không cảnh báo giả).

## Guardrails

- **File**: chỉ `.pdf`, ≤10 MB; PDF khóa mật khẩu → báo lỗi rõ.
- **Không raise**: content_check lỗi/thiếu key → degrade heuristic (keyword `subject_off_topic` + regex "Bài n:"); không làm gãy upload.
- **Cảnh báo MỀM**: subject off-topic / lệch số bài → FE hỏi "vẫn tiếp tục?", không chặn cứng.
- **Threadpool**: OCR/parse là CPU-nặng (~30–40s) → `run_in_threadpool` để không khóa event loop (Render 1 worker).

## Chi phí / Độ trễ

- Text-layer: ~ms, $0.
- OCR vision: ~vài lượt gọi/trang; Azure F0 free 2 trang/tài liệu. `MAX_OCR_PAGES=15`, `OCR_RENDER_DPI=180`.

## Identified Gaps — Defer post-MVP

- Cache OCR theo hash file để không OCR lại mỗi lần chọn cùng file mẫu.
- Số bài in dạng graphic mà vision không đọc được → hiện degrade "không số" (chấp nhận, tốt hơn số sai).
- Azure F0 giới hạn 2 trang → tài liệu dày phụ thuộc vision.

## CHANGELOG

### v2.0
- Thêm `_looks_garbled` + `_decode_uni_glyphs` → phát hiện text-layer hỏng, ép OCR.
- `content_check` reconcile số bài tất định từ chữ in (hết nhấp nháy 2/10).

### v1.0
- Chỉ pypdf text-layer + ngưỡng char/trang; OCR vision cho scan; content_check LLM đoán số bài.
