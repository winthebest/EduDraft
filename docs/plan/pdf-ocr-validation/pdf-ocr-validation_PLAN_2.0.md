# PLAN_2.0.md — PDF OCR & Content Validation

> Kế hoạch triển khai trích PDF thông minh + kiểm nội dung. Spec: [`pdf-ocr-validation_SPEC_2.0.md`](pdf-ocr-validation_SPEC_2.0.md).

## 1. Tech Stack

| Thành phần | Lựa chọn | Ghi chú |
|---|---|---|
| Text-layer | **pypdf** | trích nhanh; decode `/uniXXXX`; phát hiện garble |
| Render trang | **PyMuPDF (fitz)** | render trang → ảnh cho OCR |
| OCR chuyên dụng | **Azure Document Intelligence** (F0 free) | không bị filter RECITATION |
| OCR vision | **Qwen `qwen-vl-max`** | fallback; render trang → ảnh → LLM |
| Content check | **LLM classify** (qwen-flash) + heuristic | subject gate + nhận diện bài |

## 2. Environment Variables

```bash
OCR_ENGINE=qwen                 # qwen | azure (thứ tự thử; còn lại làm fallback)
VISION_MODEL=qwen-vl-max
OCR_MAX_CONCURRENCY=5
CLASSIFY_MODEL=                 # rỗng -> dùng resolved_model; nên đặt qwen-flash
CONTENT_CHECK_ENABLED=true      # false -> bỏ kiểm nội dung, FE về hành vi cũ
AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT=...   # tùy chọn
AZURE_DOCUMENT_INTELLIGENCE_KEY=...
# hằng số code: MAX_PDF_BYTES=10MB, MIN_CHARS_PER_PAGE=40, MAX_OCR_PAGES=15, OCR_RENDER_DPI=180
```

## 3. Logic Changes

`ingest.py`:
```python
low_confidence = num_pages == 0 or avg_chars < MIN_CHARS_PER_PAGE or _looks_garbled(text)
text = _decode_uni_glyphs(text)   # cứu /uniXXXX -> ký tự thật
# _looks_garbled: ≥8 token /uniXXXX  OR  Cyrillic > 2% chữ cái
```
`content_check.py`:
```python
detected = _reconcile_lesson(llm_detected, text)   # số bài IN THỰC ghi đè số LLM đoán
# _explicit_bai_number: dò số 1-2 chữ số quanh nhãn "Bài" (2 chiều), loại số trang 3 chữ số
```

## 4. Project Structure

```
src/services/
├── ingest.py          # extract_pdf_text, extract_pdf_smart, ocr_pdf, ocr_pdf_azure
│                      #   + _looks_garbled, _decode_uni_glyphs, subject_off_topic
└── content_check.py   # classify_source, _reconcile_lesson, _explicit_bai_number, _degraded_verdict
src/api/
└── document_routes.py # POST /documents/extract-pdf (stateless, threadpool)
```

## 5. API Endpoint

`POST /api/v1/documents/extract-pdf` (multipart `file`) → `PdfExtractOut{ text, num_pages, low_confidence, used_ocr, content_check }`. Stateless (chưa lưu DB); chạy trong `run_in_threadpool`.

## 6. Implementation Phases

### Phase 1 — Text-layer + ngưỡng scan
`extract_pdf_text` (pypdf) + `low_confidence` theo char/trang; validate file (.pdf, ≤10MB, mật khẩu).

### Phase 2 — OCR fallback
`extract_pdf_smart` chọn engine theo `OCR_ENGINE`; `ocr_pdf` (vision) + `ocr_pdf_azure`; ghép fallback.

### Phase 3 — Phát hiện text-layer hỏng
`_decode_uni_glyphs` + `_looks_garbled` → ép `low_confidence` → OCR thay vì đưa rác vào RAG.

### Phase 4 — Content check + subject gate
`classify_source` (LLM) → `is_chemistry`/`confidence`/`detected_lesson`; degrade heuristic khi lỗi.

### Phase 5 — Đối chiếu số bài tất định
`_reconcile_lesson` + `_explicit_bai_number` → hết nhấp nháy số bài; regression test.

### Phase 6 — Cache OCR *(post-MVP)*
Cache theo hash file để không OCR lại file mẫu mỗi lần chọn.

## 7. Key Dependencies

```
pypdf>=5.0.0
pymupdf>=1.24.0
python-multipart>=0.0.9
azure-ai-documentintelligence>=1.0.0   # tùy chọn
```

## 8. Rủi ro & Giải pháp

| Rủi ro | Giải pháp |
|---|---|
| Text-layer hỏng lọt vào RAG | `_looks_garbled` (uni/Cyrillic) ép OCR |
| OCR chậm/khóa event loop (Render 1 worker) | `run_in_threadpool`; `MAX_OCR_PAGES`/concurrency |
| Content check lỗi/thiếu key làm gãy upload | KHÔNG raise — degrade heuristic |
| Số bài LLM đoán sai/nhấp nháy | reconcile tất định từ chữ in |
| Azure F0 chỉ 2 trang | fallback vision Qwen |

## 9. Milestones

- **M1** — Trích text-layer + báo lỗi file rõ ràng.
- **M2** — OCR fallback (scan) chạy được.
- **M3** — Phát hiện garble → OCR + số bài tất định.
- **M4** — Content check subject gate + cảnh báo mềm ở FE.

## CHANGELOG

### v2.0 — garble detection + số bài tất định
### v1.0 — pypdf text-layer + OCR vision cho scan
