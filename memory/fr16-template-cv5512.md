---
name: fr16-template-cv5512
description: FR-16 template library done; CV 5512 full-fidelity decision affecting FR-03
metadata:
  type: project
---

FR-16 (thư viện template CV 5512) đã làm trên nhánh `feature/fr16-template-library`: thêm `resources/templates/cv5512.json`, `src/services/templates.py`, `GET /api/v1/templates`, cột `LessonProject.template_id` (default `"cv5512"`), dropdown chọn khung ở `LessonForm.jsx`, và `template_id` trong `_build_context` (điểm bàn giao FR-03).

**Quyết định (user chọn):** template bám sát **100% CV 5512** — Mục tiêu tách 3 phần (kiến thức/năng lực/phẩm chất) + 4 hoạt động (Mở đầu/Hình thành KT/Luyện tập/Vận dụng), mỗi hoạt động có a/b/c/d (Mục tiêu/Nội dung/Sản phẩm/Tổ chức thực hiện). Cấu trúc này nằm ở field `section_schema` trong cv5512.json.

**Why:** ảnh hưởng trực tiếp [[#FR-03]] — để sinh ra đúng khung đầy đủ, FR-03 phải mở rộng schema generator: đổi `procedure` từ `{teacher_activity, student_activity}` sang `{muc_tieu, noi_dung, san_pham, to_chuc_thuc_hien}` và tách `objectives`. Việc này ripple sang `checklist.py`, `mock_data.py` (Bạn 1) và **`export_docx.py` (Bạn 2 sở hữu)** → cần phối hợp Bạn 2.

**How to apply:** Khi làm FR-03, đọc `section_schema` của template để định hình JSON output; `exemplar` trong cv5512.json hiện = `null`, chờ user bỏ 1-2 giáo án Hóa mẫu vào `data/` (đã có `data/template_5512.md` là khung trống). FR-16 cố ý KHÔNG đụng generator để giữ PR nhỏ, CI xanh.

**FR-03 ĐÃ LÀM** (nhánh `feature/fr03-fill-template`, xếp chồng trên FR-16): đổi `LessonDraft.objectives` → dict 3 phần (`kien_thuc/nang_luc/pham_chat`), `ProcedureStep` → `{phase, duration_minutes, muc_tieu, noi_dung, san_pham, to_chuc_thuc_hien}` (bỏ teacher/student). `generate_core(context, sources, template)` tự lấy template qua `get_template(context["template_id"])` → KHÔNG cần sửa lesson_nodes/graph. Đã sửa: generator, mock_data, checklist (#1,#6,#7), export_docx (Bạn 2 ủy quyền), Editor.jsx. Giữ tương thích ngược 2 draft cũ trong DB bằng union type + `extra="allow"`. `low_confidence_sections` đã thêm vào schema nhưng chưa có logic populate (chờ FR-02). Bạn 2 đã đồng ý giao toàn bộ cho user quyết. Test: 35 xanh, ruff sạch. **Còn thiếu:** exemplar thật trong cv5512.json.
