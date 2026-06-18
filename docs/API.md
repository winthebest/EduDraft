# EduDraft AI — API Reference

Base URL (dev): `http://localhost:8000`
Mọi route nghiệp vụ nằm dưới prefix **`/api/v1`**.
Tài liệu tương tác (auto-generated): **`http://localhost:8000/docs`** (Swagger UI).

## Xác thực

- Đăng ký tại `POST /api/v1/auth/register`; đăng nhập tại `POST /api/v1/auth/login` để backend set JWT trong HttpOnly cookie.
- Mọi endpoint nghiệp vụ yêu cầu cookie đăng nhập. Backend vẫn hỗ trợ Bearer token fallback cho API client thủ công:

  ```
  Authorization: Bearer <token>
  ```

- Thiếu/sai/hết hạn cookie/token → `401 Unauthorized`.
- Tài khoản demo: `demo@edudraft.ai` / `demo123`.

## Mã lỗi chung

| Mã | Khi nào |
|----|---------|
| `401` | Thiếu hoặc sai cookie/token; sai email/mật khẩu. |
| `404` | Không tìm thấy project / draft (hoặc không thuộc quyền sở hữu). |
| `422` | Body không hợp lệ (Pydantic validation). |

Lỗi trả về dạng `{ "detail": "..." }`.

---

## Meta

### `GET /health`
Không cần auth. Kiểm tra server sống.
```json
{ "status": "ok", "env": "development" }
```

### `GET /api/v1/status`
Không cần auth. Cho biết model và LLM có sẵn không.
```json
{ "status": "ready", "app": "EduDraft AI", "model": "gpt-4o-mini", "llm_available": false }
```

---

## Auth

### `POST /api/v1/auth/register`
Không cần auth. Tạo tài khoản mới, không tự đăng nhập.

**Request**
```json
{ "email": "teacher@example.com", "password": "secret123", "display_name": "Cô Mai" }
```

**Response `201`**
```json
{
  "user": { "id": 2, "email": "teacher@example.com", "display_name": "Cô Mai" }
}
```
Email đã tồn tại → `409`.

### `POST /api/v1/auth/login`
Không cần auth.

**Request**
```json
{ "email": "demo@edudraft.ai", "password": "demo123" }
```

**Response `200`**
Set-Cookie: `edudraft_token=<jwt>; HttpOnly; SameSite=Lax; Path=/`
```json
{
  "user": { "id": 1, "email": "demo@edudraft.ai", "display_name": "Demo" }
}
```
Sai thông tin → `401`.

### `GET /api/v1/auth/me`
Cần cookie đăng nhập. Trả user hiện tại.
```json
{ "id": 1, "email": "demo@edudraft.ai", "display_name": "Giáo viên Demo" }
```

### `POST /api/v1/auth/logout`
Xóa cookie đăng nhập và trả `ok`.
```json
{ "status": "ok" }
```

---

## Projects

### `GET /api/v1/projects`
Liệt kê project của user hiện tại. Trả `list[ProjectOut]`.

### `POST /api/v1/projects`
Tạo project mới. Trả `ProjectOut`, status `201`.

**Request (`ProjectCreate`)** — chỉ `title` bắt buộc, còn lại có mặc định:
```json
{
  "title": "Axit sunfuric và tính chất",
  "subject": "chemistry",
  "grade_level": 9,
  "duration_minutes": 45,
  "unit_topic": "Axit",
  "textbook_series": "KNTT",
  "lesson_name": "Bài 12 — Axit",
  "num_periods": 2,
  "template_id": "cv5512",
  "objectives": ["Nêu được tính chất hóa học của H2SO4"],
  "key_concepts": ["tính axit", "phản ứng với kim loại"],
  "lesson_type": "ly_thuyet",
  "student_level": "mixed",
  "classroom_context": {
    "class_size": 40,
    "equipment": ["ống nghiệm"],
    "chemicals_available": ["H2SO4 loãng"],
    "safety_constraints": "không dùng axit đặc",
    "notes": ""
  },
  "available_materials": ["SGK Hóa 9"],
  "safety_constraints": "",
  "output_options": ["lesson_plan", "worksheet", "quick_quiz", "answer_key"]
}
```

**Enum:**
- `lesson_type`: `ly_thuyet` · `luyen_tap` · `thuc_hanh` · `on_tap`
- `student_level`: `basic` · `mixed` · `advanced`
- `textbook_series` (FR-01): `KNTT` (Kết nối tri thức) · `CTST` (Chân trời sáng tạo) · `CanhDieu` (Cánh diều)
- `status` (chỉ đọc/cập nhật): `draft` · `reviewed` · `exported`

**Trường FR-01:** `textbook_series` (mặc định `KNTT`), `lesson_name` (tên bài theo SGK), `num_periods` (số tiết, mặc định 1).

### `DELETE /api/v1/projects/{id}`
Xóa project (cascade xóa draft + documents). Trả `204 No Content`. Không thuộc quyền sở hữu / không tồn tại → `404`.

### `GET /api/v1/projects/{id}`
Lấy 1 project. Trả `ProjectOut` (gồm `has_draft: bool`). Không thuộc quyền sở hữu → `404`.

### `PUT /api/v1/projects/{id}`
Cập nhật từng phần (`ProjectUpdate` — mọi field optional). Trả `ProjectOut`.

**`ProjectOut`** (rút gọn):
```json
{
  "id": 1, "owner_id": 1, "title": "...", "subject": "chemistry",
  "grade_level": 9, "duration_minutes": 45, "unit_topic": "Axit",
  "template_id": "cv5512",
  "objectives": [...], "key_concepts": [...],
  "lesson_type": "ly_thuyet", "student_level": "mixed",
  "classroom_context": {...}, "available_materials": [...],
  "safety_constraints": "", "output_options": [...],
  "status": "draft", "has_draft": false,
  "created_at": "...", "updated_at": "..."
}
```

`template_id` (mặc định `"cv5512"`): khung giáo án project bám theo — xem mục **Templates**.

---

## Templates (FR-16 — thư viện khung giáo án)

### `GET /api/v1/templates`
Cần auth. Trả danh sách khung giáo án có sẵn (`list[LessonTemplate]`), mặc định CV 5512 đứng đầu.

**Response `200`**
```json
[
  {
    "id": "cv5512",
    "name": "Khung CV 5512 (Phụ lục IV - Bộ GD&ĐT)",
    "description": "Khung kế hoạch bài dạy theo Công văn 5512...",
    "sections": [
      "muc_tieu_kien_thuc", "muc_tieu_nang_luc", "muc_tieu_pham_chat",
      "thiet_bi_hoc_lieu",
      "hoat_dong_1_mo_dau", "hoat_dong_2_hinh_thanh_kien_thuc",
      "hoat_dong_3_luyen_tap", "hoat_dong_4_van_dung"
    ],
    "section_schema": { "muc_tieu": {...}, "tien_trinh": {...} },
    "exemplar": null
  }
]
```
- `sections`: danh sách mục bắt buộc — FR-03 sẽ ép giáo án sinh ra bám đúng.
- `section_schema`: cấu trúc đầy đủ CV 5512 (Mục tiêu 3 phần; 4 hoạt động, mỗi hoạt động có Mục tiêu / Nội dung / Sản phẩm / Tổ chức thực hiện).
- `exemplar`: giáo án mẫu few-shot cho FR-03 (hiện `null`, bổ sung sau).

Gắn khung cho project bằng `template_id` trong `POST /api/v1/projects`.

---

## Documents (nguồn cho RAG)

### `POST /api/v1/projects/{id}/documents`
Thêm tài liệu nguồn (dán văn bản). Trả `DocumentOut`, status `201`.

**Request (`DocumentCreate`)**
```json
{ "filename": "sgk_hoa9.txt", "content": "Nội dung tài liệu..." }
```

### `POST /api/v1/documents/extract-pdf` (FR-02)
Upload **1 file PDF** (multipart, field `file`) → trích text trả về. **Không lưu DB**:
giáo viên rà / sửa text rồi mới lưu nguồn qua `POST /api/v1/projects/{id}/documents`.

- Body: `multipart/form-data`, `file=<PDF>` (tối đa 10 MB).
- Trích text-layer bằng `pypdf`. Nếu là **PDF scan ảnh** (ít/không có text) và có API key thật
  → tự **OCR bằng vision model** (`VISION_MODEL`, mặc định `gpt-4o`) qua PyMuPDF render trang.
- Lỗi: `400` (đuôi không phải `.pdf`), `422` (không đọc được PDF / PDF mật khẩu), `401` (chưa đăng nhập).

**Response (`PdfExtractOut`)**
```json
{ "filename": "sgk.pdf", "text": "Nội dung trích...", "num_pages": 3, "low_confidence": false, "used_ocr": true }
```
> `low_confidence = true` khi vẫn không trích được text (scan ảnh + không có API key để OCR) → frontend nhắc giáo viên nhập tay.
> `used_ocr = true` khi text lấy từ vision OCR (PDF scan).

---

## Generate / Draft / Checklist

### `POST /api/v1/projects/{id}/classify` (FR-18)
Đề xuất **loại bài** từ thông tin project + tài liệu nguồn (1 call LLM temp≈0, fallback
heuristic khi không có key). **Không tự lưu** — giáo viên xác nhận rồi lưu qua
`PUT /projects/{id}` (field `lesson_type`). Kết quả liên kết safety gate (FR-13).

**Response (`ClassifyOut`)**
```json
{ "lesson_type": "thuc_hanh", "confidence": 0.65, "reason": "...", "used_mock": true }
```
- `lesson_type`: `"ly_thuyet"` (lý thuyết) hoặc `"thuc_hanh"` (có thí nghiệm/thực hành).
- `used_mock = true` khi dùng heuristic từ khóa (chưa có API key thật).

### `POST /api/v1/projects/{id}/generate`
Chạy LangGraph generator (blocking) → lưu draft + checklist, trả về kết quả.

**Shape `draft` (FR-03 — bám khung CV 5512):**
- `objectives` là **object 3 phần**: `{ "kien_thuc": [str], "nang_luc": [str], "pham_chat": [str] }`.
- `procedure[]` mỗi hoạt động: `{ "phase": str, "duration_minutes": int, "muc_tieu": str, "noi_dung": str, "san_pham": str, "to_chuc_thuc_hien": str }` (CV 5512 a/b/c/d). *Đã bỏ `teacher_activity`/`student_activity`.*
- `low_confidence_sections: [str]` — đánh dấu phần sinh từ nguồn ảnh chưa chắc chắn (FR-02).

**Response (`GenerateResponse`)**
```json
{
  "project_id": 1,
  "draft": {
    "lesson_overview": "...",
    "objectives": { "kien_thuc": ["..."], "nang_luc": ["..."], "pham_chat": ["..."] },
    "procedure": [
      { "phase": "Hoạt động 1: Mở đầu", "duration_minutes": 7,
        "muc_tieu": "...", "noi_dung": "...", "san_pham": "...", "to_chuc_thuc_hien": "..." }
    ],
    "worksheet": [], "quiz": [], "answer_key": [],
    "safety_notes": [], "differentiation": {}, "homework": "...",
    "low_confidence_sections": [] },
  "checklist": [
    { "key": "objectives", "label": "Có lesson objectives", "status": "pass",
      "explanation": "...", "evidence": "...", "suggestion": "" }
  ],
  "source_chunks": [ { "doc_id": 1, "filename": "...", "heading": "...", "text": "...", "score": 0.8 } ],
  "warnings": ["Nhóm 'quiz + answer key' dùng mock fallback."],
  "used_mock": true,
  "elapsed_seconds": 1.23
}
```
`checklist[].status` ∈ `pass` · `warn` · `fail`. `used_mock=true` nghĩa là ít nhất 1 nhóm dùng mock (chưa cấu hình LLM thật).

### `GET /api/v1/projects/{id}/draft`
Lấy draft đã sinh. Chưa generate → `404`. Trả `DraftOut`:
```json
{ "project_id": 1, "draft": {...}, "checklist": [...], "source_chunks": [...], "status": "draft" }
```

### `PUT /api/v1/projects/{id}/draft`
Lưu chỉnh sửa từ Editor. Các module gửi lên được **merge** vào draft hiện tại.

**Request (`DraftUpdate`)**
```json
{
  "draft": { "homework": "Làm bài 1-3 SGK trang 19" },
  "recompute_checklist": true,
  "status": "reviewed"
}
```
- `draft`: chỉ cần gửi các module thay đổi (sẽ merge, không ghi đè toàn bộ).
- `recompute_checklist` (mặc định `true`): tính lại checklist sau khi merge.
- `status` (optional): cập nhật trạng thái project.

Trả `DraftOut`.

### `POST /api/v1/projects/{id}/checklist`
Chạy lại checklist rule-based trên draft hiện tại (không sinh lại nội dung). Trả `list[ChecklistItem]`.

---

## Export

### `GET /api/v1/projects/{id}/export.docx`
Tải giáo án dạng Word. Đặt project về `status = "exported"`.

- **Response:** binary `.docx`
  (`Content-Type: application/vnd.openxmlformats-officedocument.wordprocessingml.document`,
  `Content-Disposition: attachment; filename="giao_an_{id}.docx"`).
- Cần cookie đăng nhập → frontend tải dạng blob rồi trigger download.
- Công thức hóa học được render đúng chỉ số dưới (vd `H₂SO₄`).

---

## Tóm tắt endpoints

| Method | Path | Mô tả |
|--------|------|-------|
| GET | `/health` | Health check |
| GET | `/api/v1/status` | Trạng thái app + LLM |
| POST | `/api/v1/auth/register` | Đăng ký tài khoản |
| POST | `/api/v1/auth/login` | Đăng nhập, nhận HttpOnly cookie |
| GET | `/api/v1/auth/me` | User hiện tại |
| POST | `/api/v1/auth/logout` | Đăng xuất |
| GET | `/api/v1/templates` | Danh sách khung giáo án (CV 5512) |
| GET | `/api/v1/projects` | Danh sách project |
| POST | `/api/v1/projects` | Tạo project |
| GET | `/api/v1/projects/{id}` | Chi tiết project |
| PUT | `/api/v1/projects/{id}` | Cập nhật project |
| DELETE | `/api/v1/projects/{id}` | Xóa project (cascade draft + documents) |
| POST | `/api/v1/projects/{id}/documents` | Thêm tài liệu nguồn |
| POST | `/api/v1/documents/extract-pdf` | Trích text từ PDF nguồn (FR-02) |
| POST | `/api/v1/projects/{id}/classify` | Đề xuất loại bài (FR-18) |
| POST | `/api/v1/projects/{id}/generate` | Sinh nháp giáo án |
| GET | `/api/v1/projects/{id}/draft` | Lấy draft |
| PUT | `/api/v1/projects/{id}/draft` | Lưu chỉnh sửa draft |
| POST | `/api/v1/projects/{id}/checklist` | Tính lại checklist |
| GET | `/api/v1/projects/{id}/export.docx` | Export Word |
