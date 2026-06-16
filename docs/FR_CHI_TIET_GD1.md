# 📋 Đặc tả chi tiết từng FR — GĐ 1 (EduDraft AI)

> File này mô tả **cụ thể phải làm gì** cho 6 FR còn thiếu của GĐ 1 (theo PRD v1.3).
> Mỗi FR: Mục tiêu → File đụng tới → Việc Backend → Việc Frontend → Thay đổi schema/DB → Tiêu chí nghiệm thu (DoD) → Phụ thuộc.
> Đọc kèm: `PHAN_CONG_TASK.md` (ai làm gì) · `docs/PRD_EduDraft_v1.3.md` (yêu cầu gốc).
> Cập nhật: 15/06/2026

---

## Bảng tra nhanh

| FR | Tên | TT | Chủ trì | Phụ thuộc | Đợt |
|----|-----|----|---------|-----------|-----|
| FR-16 | Thư viện template CV 5512 | ❌ | 🔵 Bạn 1 | — | 1 |
| FR-01 | Form bộ sách / tên bài / số tiết | ⚠️ | 🟡 Bạn 2 | — | 1 |
| FR-02 | Upload ảnh/PDF SGK + vision | ⚠️ | 🟡 Bạn 2 | — | 1 |
| FR-18 | Nhận diện loại bài + xác nhận | ❌ | 🔵 Bạn 1 | FR-02 | 2 |
| FR-03 | Sinh giáo án điền vào template | ⚠️ | 🔵 Bạn 1 | FR-16 | 2 |
| FR-13 | Enforce safety gate (chặn export) | ⚠️ | 🟡 Bạn 2 | FR-18 | 3 |

> Ký hiệu trạng thái: ✅ Done · ⚠️ Một phần · ❌ Chưa làm.

---

# FR-16 — Thư viện template giáo án (khung CV 5512)

**Trạng thái:** ❌ Chưa làm · **Chủ trì:** 🔵 Bạn 1 · **Đợt 1** (làm trước, FR-03 phụ thuộc)

### 🎯 Mục tiêu
Cho giáo viên **chọn 1 khung giáo án CV 5512 có sẵn** hoặc **upload template riêng của trường**. Khung này định nghĩa các section bắt buộc để FR-03 sinh giáo án bám đúng. Kèm 1–2 giáo án mẫu làm **few-shot exemplar** khi gen (tách bạch "ví dụ tham khảo", không nhồi vào output).

### 📂 File đụng tới
- `src/services/` → thêm `templates.py` (định nghĩa + load template)
- `resources/` hoặc `sample_data/` → file JSON khung CV 5512 + exemplar
- `src/models/schemas.py` → schema `LessonTemplate`
- `src/api/lesson_routes.py` → endpoint list template + (tùy chọn) upload
- FE: `pages/LessonForm.jsx` → dropdown chọn template

### 🔧 Việc Backend
1. Định nghĩa **khung CV 5512 chuẩn** dưới dạng JSON: danh sách section bắt buộc, ví dụ:
   `["muc_tieu", "khoi_dong", "hinh_thanh_kien_thuc", "luyen_tap", "van_dung", "danh_gia", "bai_tap_ve_nha"]` (khớp `procedure`/khóa hiện có trong `generate_core`).
2. Lưu 1–2 **giáo án mẫu hoàn chỉnh** (exemplar) vào `resources/templates/` để truyền vào prompt như few-shot.
3. `templates.py`:
   - `list_templates() -> list[LessonTemplate]` — trả template có sẵn.
   - `get_template(id) -> LessonTemplate` — lấy khung theo id (dùng cho FR-03).
4. Endpoint `GET /api/v1/templates` — trả danh sách template (id, tên, sections).
5. (Tùy chọn P0-) `POST /api/v1/templates` — upload template trường (parse cấu trúc → sections).

### 🖥️ Việc Frontend
- `LessonForm.jsx`: dropdown "Chọn khung giáo án" (mặc định CV 5512); lưu `template_id` vào project khi tạo.

### 🗄️ Thay đổi schema/DB
- `schemas.py`: `class LessonTemplate { id: str; name: str; sections: list[str]; exemplar: dict | None }`
- `db_models.py` + `lesson_projects`: thêm cột `template_id: str` (mặc định `"cv5512"`).

### ✅ Tiêu chí nghiệm thu
- [ ] `GET /templates` trả ≥ 1 khung CV 5512 với danh sách sections.
- [ ] Tạo project có gắn `template_id`; FR-03 đọc được template để điền.
- [ ] Exemplar được truyền vào prompt nhưng **không** lọt vào output giáo án.

---

# FR-01 — Form thông tin: bộ sách, tên bài, số tiết

**Trạng thái:** ⚠️ Một phần · **Chủ trì:** 🟡 Bạn 2 · **Đợt 1** (độc lập)

### 🎯 Mục tiêu
Bổ sung 3 trường còn thiếu vào form tạo bài: **bộ sách** (Kết nối tri thức / Chân trời sáng tạo / Cánh diều), **tên bài**, **số tiết**. (Đã có sẵn: khối lớp, thời lượng, mục tiêu, key concepts, loại bài, trình độ HS, bối cảnh lớp.)

### 📂 File đụng tới
- `src/models/schemas.py` ⚠️ **(file dùng chung — báo Bạn 1 trước)**
- `src/models/db_models.py` → bảng `lesson_projects`
- `src/api/lesson_routes.py` → `ProjectCreate` / `ProjectUpdate` / `_build_context`
- FE: `pages/LessonForm.jsx`

### 🔧 Việc Backend
1. `schemas.py`: thêm vào `ProjectCreate` / `ProjectOut`:
   - `textbook_series: str` (enum: `"KNTT" | "CTST" | "CanhDieu"`)
   - `lesson_name: str` (tên bài)
   - `num_periods: int` (số tiết, mặc định 1)
2. `db_models.py`: thêm 3 cột tương ứng vào `LessonProject`.
3. `lesson_routes._build_context()`: đưa 3 trường mới vào dict `context` để generator dùng.
4. `generator._context_block()`: thêm dòng "Bộ sách", "Tên bài", "Số tiết" vào prompt context.

### 🖥️ Việc Frontend
- `LessonForm.jsx`: thêm 3 input — dropdown bộ sách, text tên bài, number số tiết. Validate trường bắt buộc trước khi submit.

### 🗄️ Thay đổi schema/DB
- 3 cột mới ở `lesson_projects`. Vì chưa dùng Alembic (MVP tạo bảng tự động), xóa file `data/edudraft.db` cũ khi dev hoặc thêm cột nullable.

### ✅ Tiêu chí nghiệm thu
- [ ] Tạo project gửi đủ 3 trường mới; DB lưu đúng.
- [ ] Prompt generator có chứa bộ sách + tên bài + số tiết.
- [ ] Validate: thiếu trường bắt buộc → báo lỗi rõ ở UI.

> ⚠️ **Quan trọng:** trường này đụng `schemas.py` → mở 1 PR nhỏ riêng, merge sớm để Bạn 1 rebase, tránh xung đột.

---

# FR-02 — Upload ảnh/PDF SGK + vision LLM

**Trạng thái:** ⚠️ Một phần · **Chủ trì:** 🟡 Bạn 2 · **Đợt 1** → mở khóa FR-18

### 🎯 Mục tiêu
Ngoài dán text (đã có), cho **upload ảnh hoặc PDF SGK**; hệ thống dùng **vision LLM / PDF parser** trích text ra. **Giáo viên xem và sửa text trước khi gen** (không tự dùng text OCR chưa duyệt — NFR/Ch.6.1).

### 📂 File đụng tới
- `src/api/lesson_routes.py` → endpoint upload mới
- `src/services/` → thêm `ingest.py` (parse PDF + gọi vision)
- `src/services/llm.py` → thêm hàm gọi model vision
- `src/models/schemas.py` → `DocumentCreate` mở rộng / response trích text
- FE: `pages/LessonForm.jsx` (hoặc bước upload riêng)

### 🔧 Việc Backend
1. **Chốt model vision trước** — `gpt-4o-mini` text **không đủ**; cần `gpt-4o` / Claude vision (ghi vào `.env`: `VISION_MODEL`).
2. `ingest.py`:
   - PDF → trích text bằng thư viện (vd `pypdf`); nếu PDF scan ảnh → đẩy qua vision.
   - Ảnh (PNG/JPG) → gọi vision LLM, prompt: "trích nguyên văn nội dung SGK, công thức hóa học dùng Unicode thuần".
3. Endpoint `POST /api/v1/projects/{id}/documents/upload` (multipart): nhận file → trích text → trả `{filename, extracted_text, low_confidence: bool}`.
4. Sau khi giáo viên xác nhận text → lưu vào bảng `documents` (tái dùng `add_document` hiện có).

### 🖥️ Việc Frontend
- Ô upload file (ảnh/PDF) trong luồng tạo bài.
- Hiển thị **text trích ra trong textarea cho giáo viên sửa** → nút "Xác nhận & lưu nguồn".
- Đánh dấu phần `low_confidence` (vd nền vàng) để giáo viên rà kỹ.

### 🗄️ Thay đổi schema/DB
- Không cần bảng mới (dùng `documents`). Có thể thêm cột `source_type: "text" | "image" | "pdf"`.

### ✅ Tiêu chí nghiệm thu
- [ ] Upload 1 ảnh SGK Hóa → trả text đọc được, công thức Unicode (H₂SO₄…).
- [ ] Giáo viên sửa được text trước khi lưu; chỉ text đã xác nhận mới vào RAG.
- [ ] Upload PDF nhiều trang → trích đủ nội dung.

---

# FR-18 — Tự nhận diện loại bài (có thí nghiệm) + xác nhận

**Trạng thái:** ❌ Chưa làm · **Chủ trì:** 🔵 Bạn 1 · **Đợt 2** · **Phụ thuộc: FR-02**

### 🎯 Mục tiêu
LLM **đọc nội dung SGK và phân loại loại bài** (lý thuyết / có thí nghiệm–thực hành). **Hiển thị cho giáo viên xác nhận/sửa** trước khi sinh. Kết quả quyết định yêu cầu an toàn (liên kết FR-13).

### 📂 File đụng tới
- `src/services/generator.py` (hoặc thêm `classify.py`)
- `src/agents/nodes/lesson_nodes.py` + `src/agents/graph.py` (thêm node phân loại, tùy chọn)
- `src/api/lesson_routes.py` → endpoint classify
- `src/models/schemas.py` → schema kết quả phân loại
- FE: màn xác nhận loại bài (`Editor.jsx` hoặc bước riêng)

### 🔧 Việc Backend
1. Hàm `classify_lesson_type(context, sources) -> {"lesson_type": "ly_thuyet"|"thi_nghiem", "confidence": float, "reason": str}`:
   - 1 call LLM, input = nội dung SGK đã trích (FR-02) + tên bài.
   - Temperature ≈ 0 để ổn định.
2. Endpoint `POST /api/v1/projects/{id}/classify` → trả đề xuất loại bài.
3. Lưu loại bài đã xác nhận vào `lesson_projects.lesson_type` (cột đã có) → generator & safety gate dùng.
4. (Tùy chọn) gắn thành node trước `core` trong graph, hoặc gọi tách trước khi `generate`.

### 🖥️ Việc Frontend
- Sau khi upload SGK: hiển thị "AI nhận định: **bài có thí nghiệm** (độ tin cậy 0.9)" + nút **Xác nhận** / **Đổi sang lý thuyết**.
- Lưu lựa chọn của giáo viên trước khi bấm Generate.

### 🗄️ Thay đổi schema/DB
- Tái dùng `lesson_type` ở `lesson_projects`. Có thể thêm `lesson_type_confirmed: bool`.

### ✅ Tiêu chí nghiệm thu
- [ ] Bài có thí nghiệm → AI đề xuất `thi_nghiem` đúng (test trên vài bài mẫu, target ≥ 85%).
- [ ] Giáo viên đổi được lựa chọn; giá trị xác nhận được lưu.
- [ ] Loại bài xác nhận chảy đúng vào safety gate (FR-13) khi generate.

---

# FR-03 — Sinh giáo án điền vào template đã chọn

**Trạng thái:** ⚠️ Một phần · **Chủ trì:** 🔵 Bạn 1 · **Đợt 2** · **Phụ thuộc: FR-16**

### 🎯 Mục tiêu
Hiện generator sinh giáo án theo **schema cố định**. Cần sửa để **bám khung template *đã chọn*** (FR-16): đúng section bắt buộc, dùng exemplar làm few-shot. Thêm: đánh dấu low-confidence cho text trích từ ảnh.

### 📂 File đụng tới
- `src/services/generator.py` (`generate_core`, `_context_block`, `_SYSTEM`)
- `src/agents/nodes/lesson_nodes.py` (`gen_core_node` truyền template)
- `src/services/templates.py` (từ FR-16)

### 🔧 Việc Backend
1. `generate_core(context, sources, template)`: nhận thêm `template` từ FR-16.
   - Sinh **đúng các section** template yêu cầu (ánh xạ `template.sections` → khóa JSON output).
   - Truyền `template.exemplar` vào prompt như **few-shot ví dụ tham khảo** (nhấn mạnh: học cấu trúc, không copy nội dung).
2. `_context_block`: chèn block "KHUNG GIÁO ÁN BẮT BUỘC" liệt kê sections.
3. `gen_core_node`: lấy `template` theo `context["template_id"]` rồi truyền xuống.
4. Đánh dấu `low_confidence` cho nội dung sinh từ nguồn ảnh chưa chắc chắn (cờ trong draft).

### 🖥️ Việc Frontend
- `Editor.jsx`: hiển thị giáo án theo đúng thứ tự section của template; phần `low_confidence` tô màu cảnh báo.

### 🗄️ Thay đổi schema/DB
- Không bắt buộc; output draft có thể thêm field `low_confidence_sections: list[str]`.

### ✅ Tiêu chí nghiệm thu
- [ ] Chọn template CV 5512 → giáo án sinh ra có **đúng & đủ** các section của template.
- [ ] Đổi sang template trường (FR-16) → cấu trúc output đổi theo.
- [ ] Exemplar không bị copy nguyên văn vào output.
- [ ] Checklist 13 tiêu chí vẫn chạy bình thường sau thay đổi.

---

# FR-13 — Enforce safety gate (chặn export khi thiếu an toàn)

**Trạng thái:** ⚠️ Một phần · **Chủ trì:** 🟡 Bạn 2 · **Đợt 3** · **Phụ thuộc: FR-18**

### 🎯 Mục tiêu
Hiện tại: bài thí nghiệm thiếu `safety_notes` → checklist tính **FAIL** (đã có ở `checklist.py`), **nhưng `export.docx` vẫn cho tải**. Cần **chặn export final** khi tiêu chí an toàn = fail.

### 📂 File đụng tới
- `src/api/lesson_routes.py` (`export_docx`)
- `src/services/checklist.py` (hàm kiểm tiêu chí safety)
- FE: `pages/Editor.jsx` (vô hiệu nút Export + thông báo)

### 🔧 Việc Backend
1. Thêm helper `has_blocking_safety_fail(checklist) -> bool` trong `checklist.py` (lọc đúng tiêu chí an toàn ở trạng thái fail).
2. Trong `export_docx` route: trước khi build, nếu `lesson_type == "thi_nghiem"` **và** `has_blocking_safety_fail(draft.checklist_json)` → trả **HTTP 409** với message "Phải bổ sung lưu ý an toàn trước khi export".
3. (Tùy chọn) cho phép override bằng cờ `?force=true` chỉ khi giáo viên xác nhận — nhưng mặc định chặn.

### 🖥️ Việc Frontend
- `Editor.jsx`: nếu checklist còn safety fail → **disable nút Export** + tooltip "Bổ sung an toàn để export".
- Bắt lỗi 409 → hiện thông báo đỏ rõ ràng.

### 🗄️ Thay đổi schema/DB
- Không cần.

### ✅ Tiêu chí nghiệm thu
- [ ] Bài thí nghiệm thiếu safety → bấm Export bị chặn (409), không tải file.
- [ ] Bổ sung safety_notes → checklist pass → Export hoạt động lại.
- [ ] Bài lý thuyết (không thí nghiệm) → không bị chặn.
- [ ] Có test ở `tests/test_api/` cho cả 2 nhánh chặn/không chặn.

---

## Thứ tự thực hiện tổng (nhắc lại)

```
Đợt 1 (song song, làm ngay):
   🔵 FR-16 (template)        🟡 FR-01 (form) + FR-02 (upload SGK)

Đợt 2 (sau khi tiền đề xong):
   🔵 FR-03 (cần FR-16)       🔵 FR-18 (cần FR-02 — text SGK)

Đợt 3 (khóa luồng cuối):
   🟡 FR-13 (cần FR-18 — loại bài)
```

**Sync points bắt buộc báo nhau:**
- FR-01 merge `schemas.py` xong → báo Bạn 1 rebase.
- FR-02 xong (có text SGK) → báo Bạn 1 bắt FR-18.
- FR-18 xong (có loại bài) → báo Bạn 2 bắt FR-13.

## Việc xuyên suốt (không thuộc FR nào, làm bất kỳ lúc nào)
- Giữ CI xanh (`pytest` + `ruff`) sau mỗi PR.
- Viết test kèm theo từng FR (không để dồn cuối).
- Cập nhật `docs/API.md` mỗi khi thêm endpoint mới.
