# 🧪 Eval Evidences — EduDraft AI

> **Bằng chứng đánh giá thủ công (manual test)** cho sản phẩm **EduDraft AI** — trợ lý sinh nháp giáo án Hóa học THCS.
> Mỗi test case gồm: **Kịch bản (Input)** → **Kết quả mong đợi** → **Kết quả thực tế (Output)** → **Bằng chứng (screenshot/video)** → **Kết luận**.


---

## 📋 Bảng tổng hợp

| # | Loại kịch bản | Tên test case | Kết quả |
|---|---------------|---------------|---------|
| TC-01 | Luồng thông thường (happy path) | Tạo & sinh nháp bài **lý thuyết** | PASS |
| TC-02 | Xử lý lỗi (input) | Upload **PDF scan/ảnh hoặc file hỏng** |  PASS |
| TC-03 | Khả năng phục hồi (fallback) | Chạy **không có API key** → mock fallback |  PASS |
| TC-04 | Tính năng AI phụ trợ | **Phân loại loại bài** (FR-18) | Fail |
| TC-05 | Đầu ra / định dạng | **Export DOCX** với công thức hóa học |  PASS một phần |

---

## TC-01 — Tạo & sinh nháp bài lý thuyết (Happy path)

**Mục tiêu:** Kiểm tra luồng end-to-end cơ bản: tạo project → sinh nháp → hiển thị Editor + checklist.

**Kịch bản (Input):**
1. Đăng nhập `demo@edudraft.ai` / `demo123`.
2. Dashboard → **Tạo bài mới**, nhập:
   - Tên bài: `Cấu tạo nguyên tử`
   - Khối lớp: `Lớp 10` · Thời lượng: `45 phút`
   - Loại bài: `Lý thuyết`
   - Mục tiêu: `Nêu được cấu tạo nguyên tử gồm hạt nhân và lớp vỏ electron`
3. Bấm **Tạo & sinh nháp**.

**Kết quả mong đợi:**
- Generator (LangGraph) chạy, chuyển sang màn Editor.
- Nháp đầy đủ các module: mục tiêu, tiến trình (≥3 bước, có warm-up), kiến thức trọng tâm, quiz (5–10 câu) + answer key, phân hóa, bài tập về nhà.
- Checklist 13 tiêu chí hiển thị, đa số **pass**. Vì là bài lý thuyết → tiêu chí `equations`, `experiment`, `safety` đều **pass** với ghi chú "không bắt buộc".
- Tiêu chí `duration` (thời lượng): tổng các bước ≈ 45 phút → **pass** (chênh ≤ 5 phút).

**Kết quả thực tế (Output):** Generator chạy xong, chuyển sang màn **Lesson Editor**. Nháp hiển thị đầy đủ các module: mục tiêu, tiến trình nhiều bước (có hoạt động mở bài/warm-up), kiến thức trọng tâm, quiz kèm đáp án, phân hóa và bài tập về nhà. Bảng **Quality checklist** bên phải hiện 13 tiêu chí, đa số **pass** (xanh). Có thể chỉnh sửa trực tiếp và export.

**Bằng chứng:**

![TC-01 form tạo bài](screenshots/tc01-form1.png)
![TC-01 form tạo bài](screenshots/tc01-form2.png)
![TC-01 form tạo bài](screenshots/tc01-form3.png)
![TC-01 editor + checklist](screenshots/tc01-editor.png)

**Kết luận:** ✅ **PASS** — luồng end-to-end chạy đủ module, checklist đa số pass, Editor hiển thị và chỉnh sửa được.

---

## TC-02 — Upload PDF scan/ảnh hoặc file hỏng (Xử lý lỗi)

**Mục tiêu:** Kiểm tra hệ thống xử lý input lỗi một cách an toàn (không crash), báo lỗi/cảnh báo rõ ràng. Trọng tâm của branch `fix-OCR`.

**Kịch bản (Input):** chạy lần lượt 3 ca con qua chức năng dán/upload tài liệu nguồn (`POST /api/v1/documents/extract-pdf` hoặc nút upload trong form):

| Ca | Input | Kết quả mong đợi |
|----|-------|------------------|
| 3a | File **không phải PDF** (vd `.txt` đổi đuôi) hoặc PDF hỏng | Báo lỗi rõ: *"Không đọc được file PDF."* (HTTP 4xx), không crash server |
| 3b | File **rỗng** (0 byte) | Báo lỗi: *"File rỗng."* |
| 3c | **PDF scan/ảnh** (không có text layer) | Nếu **có** API key → tự OCR bằng vision (`used_ocr=true`); nếu **không** có key → trả `low_confidence=true` + nhắc giáo viên rà lại / nhập tay (không bịa nội dung) |
| 3d (tùy chọn) | PDF > 10 MB | Báo lỗi: *"File PDF quá lớn (tối đa 10 MB)."* |

**Kết quả mong đợi (chung):** Mọi input xấu đều được bắt và phản hồi thông điệp dễ hiểu; server vẫn sống; không có nội dung "ảo" được tạo ra từ trang không đọc được (OCR ghi `[không đọc được]`).

**Kết quả thực tế (Output):**
- **3a — file không hợp lệ:** form chặn và báo cảnh báo *"Chỉ hỗ trợ file .pdf, .txt hoặc .md."*, server không crash.
- **3c — PDF scan/ảnh (có vision key):** hệ thống **tự OCR** trang scan (`used_ocr=true`), trích được ~4.104 ký tự / 142 dòng vào ô "Rà soát nội dung trích", kèm cảnh báo *"PDF scan ảnh — đã OCR tự động. Vui lòng rà lại text trích ra (có thể sai chính tả/công thức) trước khi lưu."* Không bịa nội dung, yêu cầu giáo viên rà lại.

**Bằng chứng:**

![TC-02 lỗi file không hợp lệ](screenshots/tc02-invalid.png)
![TC-02 PDF scan low_confidence / OCR](screenshots/tc02-scan.png)

**Kết luận:** ✅ **PASS** — input xấu được bắt với thông báo rõ ràng, server vẫn sống; PDF scan được OCR tự động (có key) và nhắc giáo viên rà lại, không tạo nội dung "ảo". 

---

## TC-03 — Chạy không có API key → mock fallback (Khả năng phục hồi)

**Mục tiêu:** Chứng minh sản phẩm vẫn demo được khi không có/khi LLM lỗi (chống "màn hình trắng").

**Kịch bản (Input):**
1. Đảm bảo `.env` **không** có `OPENAI_API_KEY` (hoặc để placeholder). Khởi động lại backend.
2. Gọi `GET /api/v1/status` → xác nhận `llm_available: false`.
3. Tạo bài mới bất kỳ và bấm **Tạo & sinh nháp**.

**Kết quả mong đợi:**
- Không lỗi 500. Generator rơi về **mock fallback** (`src/services/mock_data.py`), trả về một giáo án mẫu hợp lệ.
- Editor + checklist vẫn hiển thị bình thường, có thể chỉnh sửa và export.
- `status` báo `llm_available: false` và `model` tương ứng.

**Kết quả thực tế (Output):** Ở trạng thái không có key vision/LLM thật, màn trích tài liệu báo *"PDF scan ảnh nhưng chưa OCR được (thiếu API key vision?). Vui lòng nhập tay nội dung bên dưới."* — xác nhận `llm_available: false`. Khi bấm **Tạo & sinh nháp**, generator **không lỗi 500** mà rơi về mock fallback (`src/services/mock_data.py`): Editor + Quality checklist vẫn hiển thị một giáo án mẫu hợp lệ, chỉnh sửa và export được.

**Bằng chứng:**

![TC-03 status llm_available false](screenshots/tc03-status.png)
![TC-03 mock draft](screenshots/tc03-mock.png)

**Kết luận:** ✅ **PASS** — không có key thật, hệ thống fallback về mock, không "màn hình trắng", Editor hiển thị giáo án mẫu đầy đủ.

---

## TC-04 — Phân loại loại bài tự động (FR-18)

**Mục tiêu:** Kiểm tra tính năng đề xuất `lesson_type` (lý thuyết vs thực hành) + `confidence` + `reason`.

**Kịch bản (Input):** với mỗi bài, dùng chức năng phân loại (trước khi generate):

| Input tên bài / chủ đề | Kết quả mong đợi |
|------------------------|------------------|
| `Bảng tuần hoàn các nguyên tố hóa học` | `lesson_type = ly_thuyet`, có `reason` hợp lý |
| `Thí nghiệm phản ứng của kim loại với dung dịch acid` | `lesson_type = thuc_hanh` (khớp từ khóa "thí nghiệm / phản ứng / dung dịch"), `confidence` cao |

**Kết quả mong đợi:** Đề xuất đúng loại bài cho 2 ca; trả kèm `confidence ∈ [0,1]` và `reason` tiếng Việt; giáo viên có thể sửa lại đề xuất trước khi sinh nháp.

**Kết quả thực tế (Output):**
- **Ca lý thuyết (chủ đề mô hình/orbital nguyên tử):** AI nhận định `lesson_type = Lý thuyết`, `confidence = 100%`, kèm `reason` tiếng Việt hợp lý ("...tập trung vào trình bày, so sánh mô hình nguyên tử, khái niệm orbital... không có hoạt động thí nghiệm/thực hành"). Có dropdown "Xác nhận / đổi loại bài trước khi sinh" để giáo viên chỉnh.
- **Ca thực hành:** _[chưa có ảnh bằng chứng — xem ghi chú]_

**Bằng chứng:**

![TC-04 phân loại lý thuyết](screenshots/tc04-theory.png)
<!-- TODO: thiếu ảnh tc04-experiment.png (ca phân loại thực hành) -->
![TC-04 phân loại thực hành](screenshots/tc04-experiment.png)

**Kết luận:** 🟡 **Fail** — Hiện tại vẫn chưa chắc chắn phân loại đúng.
---

## TC-05 — Export DOCX với công thức hóa học (Đầu ra / định dạng)

**Mục tiêu:** Kiểm tra xuất giáo án ra Word và công thức hóa học hiển thị đúng chỉ số dưới (subscript).

**Kịch bản (Input):**
1. Mở một nháp đã sinh (chọn bài có phương trình hóa học, vd chủ đề về acid/oxide).
2. Bấm **Export DOCX**, tải file `.docx` về và mở bằng Word.

**Kết quả mong đợi:**
- Tải về file `.docx` hợp lệ, mở được trong Microsoft Word / Google Docs.
- Nội dung đầy đủ các module (mục tiêu, tiến trình, quiz, đáp án…).
- Công thức hóa học hiển thị **chỉ số dưới đúng**, vd `H₂SO₄`, `Fe₃O₄`; mũi tên phản ứng dùng `→`.

**Kết quả thực tế (Output):** Tải về file `.docx` hợp lệ, mở được trong Word. Nội dung đầy đủ các module: mục tiêu, tiến trình, quiz (5 câu) + đáp án/hướng dẫn chấm, gợi ý slide, bài tập về nhà, và **Bảng kiểm chất lượng (EduDraft)** với các tiêu chí PASS/WARN. _Lưu ý: bài demo dùng để export ("Thành phần của nguyên tử") không chứa phương trình hóa học nên chưa minh họa được chỉ số dưới `H₂SO₄`/`Fe₃O₄`._

**Bằng chứng:**

![TC-05 file docx mở trong Word](screenshots/tc05-docx1.png)
![TC-05 file docx mở trong Word](screenshots/tc05-docx2.png)

**Kết luận:** 🟡 **PASS một phần** — export DOCX chạy tốt, file mở được, đầy đủ module + bảng kiểm. Tuy nhiên phần OCR từ file ra vẫn chưa đúng hết nên nội dung bên trong chỉ đúng 1 phần.

---

## 📊 Tổng kết

| Chỉ số | Giá trị |
|--------|---------|
| Tổng số test case | 5 |
| PASS | 3 (TC-01, TC-02, TC-03) |
| PASS một phần | 1 (TC-05) |
| FAIL | 1 (TC-04) |
| Tỉ lệ pass | 3/5 đầy đủ + 1/5 sai + 1 đúng 1 phần |

**Nhận xét chung:** Các luồng cốt lõi (happy path, xử lý lỗi input/OCR, fallback khi không có API key) hoạt động ổn định, không crash server, có thông báo rõ ràng cho người dùng. Các features chính vẫn còn các lỗi cần phải chỉnh sửa thêm.


