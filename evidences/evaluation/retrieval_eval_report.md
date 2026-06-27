# Eval RAG retrieval — đo THẬT (Voyage-4 + Chroma)

> Ngày: 2026-06-23 · Nhánh: `feature/eval-retrieval` · Script: `evidences/eval_retrieval.py`
> Mục đích: kiểm chứng retrieve thật (không monkeypatch) trước khi đầu tư ingest endpoint / pgvector.
> Cách chạy: `python -m evidences.eval_retrieval` (cần `VOYAGE_API_KEY`).

## Thiết lập

- 2 bài SGK Hóa 10 đã OCR, mỗi bài 1 `project_id` riêng để kiểm cách ly:
  - `Bài_2_ocr.md` — *Thành phần của nguyên tử* (project 90101).
  - `bai7_ocr.md` — *Xu hướng biến đổi tính chất nguyên tố trong chu kì/nhóm* (project 90102).
- Embed THẬT bằng Voyage-4 (1024 chiều), lưu Chroma đĩa `./data/chroma`.
- Retrieve 4 bucket 5512 (objectives / warmup / knowledge / practice), `top_k=3`/bucket.

> ⚠️ Voyage free tier = **3 RPM** (chưa thêm payment method) → script phải throttle ≥22s/call.
> Đây là blocker vận hành thật cho ingest nhiều file (xem khuyến nghị).

## Kết quả

| Tiêu chí | Bài 2 | Bài 7 | Đánh giá |
|---|---|---|---|
| Tổng chunk lấy được (dedup) | 7 | 8 | ✅ đủ ngữ liệu |
| objectives hit | 1 | 2 | ✅ đúng mục tiêu bài |
| warmup hit | 0 | 0 | ⚠️ rỗng cả 2 bài |
| knowledge hit | 3 | 3 | ✅ trúng kiến thức trọng tâm |
| practice hit | 3 | 3 | ✅ (lẫn vài chunk nhãn sai) |
| Cách ly project (rò rỉ) | 0 | 0 | ✅ chỉ lấy đúng file của project |

**Chấm tay (recall định tính):** chunk trả về **đúng chủ đề bài**, nổi đúng mục
(mục tiêu → objectives; cấu trúc/quy luật → knowledge; bài tập/EM CÓ BIẾT → practice).
Cách ly theo `project_id` chính xác tuyệt đối.

## Vấn đề phát hiện (→ Phase 4 chất lượng)

1. **Bảng OCR vụn lọt vào chunk** — chunk knowledge của Bài 7 chứa raw
   `<td>I</td><td>II</td>…`. Nhiễu thật trong kho. → fix chunking bảng (giữ nguyên khối,
   lọc `<td>`).
2. **`classify_content_type` gán sai** — vài chunk nhãn `exercise` thực ra là văn xuôi
   kiến thức ("Hạt nhân được tạo nên bởi các proton…"). Bucket mềm + dedup vẫn cứu được,
   nhưng nên tinh chỉnh classify.
3. **Bucket `warmup` rỗng cả 2 bài** — hoặc bài không có phần khởi động rõ, hoặc classify
   hiếm khi phát nhãn `warmup`. Cần kiểm nhãn warmup có thực sự được sinh không.
4. **Heading lệch chunk** — 1 chunk Bài 2 mang heading "2. Kích thước của nguyên tử" nhưng
   nội dung nói về tia âm cực → ranh giới heading/chunk lệch. Nhỏ.
5. **Điểm số khoảng 0.58–0.71** (Voyage cosine) — hợp lý cho semantic; chưa cần rerank.

## Kết luận & khuyến nghị

- ✅ **RAG retrieval đáng giữ và xây tiếp** — trả nội dung đúng, đúng mục, cách ly tốt.
  Tức là đầu tư cho ingest endpoint (3) và persistent store thật (2) là hợp lý.
- 🔜 Đưa 5 issue trên vào **Phase 4** (ưu tiên #1 bảng vụn, #2 classify).
- 🔴 **Voyage 3 RPM** là chặn vận hành thật: ingest cả bộ sách sẽ rất chậm/đụng 429 →
  cần thêm payment method HOẶC throttle+retry ở pipeline ingest trước khi nạp số lượng lớn.
