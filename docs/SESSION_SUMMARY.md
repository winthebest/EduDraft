# Tổng quan phiên làm việc — EduDraft AI

> Ghi lại toàn bộ việc đã làm trong phiên: kiểm tra PR, đánh giá sản phẩm, nâng cấp "Sinh
> nhanh" (SSE streaming), và xây tool **Tạo slide** (đã pivot sang *tạo input cho các AI tạo
> slide ngoài*). Cập nhật: 2026-06-29.

---

## ✅ Trạng thái hiện tại (đọc trước)

Đã **hoàn tất gỡ .pptx + đổi tên nút + làm lại cách đưa input** → code chạy lại được:
- `src/api/lesson/slides.py`: bỏ `import build_pptx` + endpoint `GET /export.pptx` (giữ
  `slide-plan`, `slide-input`).
- `requirements.txt`: bỏ `python-pptx`.
- `tests/test_api/test_slides.py`: bỏ test pptx, thêm test `SLIDE_APPS` có `input`.
- FE: bỏ `api.exportPptx` + nút "Tải .pptx" + state/handler pptx (Editor + Dashboard).
- Đổi nút → **"Tạo slide bằng AI"** (ExportPanel + Dashboard + tiêu đề dialog).
- **Luồng 1-chạm:** bấm 1 app trong dialog = tự sao chép input đúng loại (`SLIDE_APPS[].input`:
  markdown/prompt) + mở app; chi tiết Markdown/Prompt thu vào `<details>` để sao chép thủ công.

👉 Đã chạy lại: ruff sạch, **208 passed / 5 skipped**, FE build OK.

---

## 1. Kiểm tra PR của bạn cùng nhóm (đã merge vào `develop`)

Bạn cùng nhóm merge **PR #58, #59, #60** từ `fix/option-2-one-shot`. Đã kiểm tra:
- **Kết quả:** ổn, an toàn. 201 test pass, ruff sạch, frontend build OK (kiểm trên worktree riêng).
- **Nội dung:** chống lỗi **429/503** (Retry-After, rate-limit RPM/concurrency, tách `core_model`, `max_core_regenerate`, slot fail-open) + **bật lại "Sinh nhanh toàn bộ"** (one-shot) + vài fix FE (LinesTextarea, clamp số, FlowStepper tích xanh).
- Hướng dẫn quy trình git: `git fetch origin && git merge origin/develop` để kéo code mới về nhánh (fast-forward sạch).

---

## 2. Bản đánh giá sản phẩm (góc Head of AI)

Đã tạo bản nhận xét độc lập (điểm mạnh/yếu, rủi ro, roadmap, lời khuyên):
- **File:** `docs/PRODUCT_REVIEW_HEAD_OF_AI.md` + `docs/PRODUCT_REVIEW_HEAD_OF_AI.html` (bản HTML có style, in được).
- **Điểm chính:** kiến trúc agent tốt; rủi ro #1 = **độ chính xác Hóa học** (phương trình sai có thể lọt); cần golden eval + cắt latency + data flywheel.
- Đã sửa mục **3.4** sau khi bạn báo "đã làm rồi" (persistent pgvector + 3 tài liệu mẫu SGK → ghi nhận đã xử lý, chỉ còn mở rộng độ phủ corpus).

---

## 3. Nâng cấp "Sinh nhanh" — SSE streaming (P1 + P2)

Thay thanh tiến trình **giả** (đoán theo giờ) bằng **tiến trình thật** qua Server-Sent Events,
thêm timeout/retry và lưu-một-phần.

**Đã làm:**
- **P1.1 — Streaming thật:** backend phát sự kiện từng mốc pipeline (retrieve → core → extras → checklist → regen); FE hiện đúng bước.
- **P1.2 — Timeout + Thử lại:** FE có idle-timeout (180s) + nút "Thử lại" khi 429/503/timeout.
- **P2.1 — Đặt lại kỳ vọng:** sửa copy card "Sinh nhanh" (nói rõ ~20–60s, nặng hơn flow từng bước).
- **P2.2 — Lưu một phần:** lỗi giữa chừng vẫn giữ phần đã sinh (`ok=false`), không mất cả mẻ.

**File đụng:**
| File | Thay đổi |
|---|---|
| `src/agents/graph.py` | `stream_generator()`, `_result_from_state()` |
| `src/api/lesson/generate.py` | `POST /generate/stream` (SSE), `_persist_generated()`, refactor `generate` |
| `frontend/src/api.js` | `generateStream()` (fetch SSE + idle timeout) |
| `frontend/src/components/GenerateProgress.jsx` | nhận `stage` thật |
| `frontend/src/pages/Editor.jsx` | state `genStage/genRegen/genError`, wiring stream, banner Thử lại, copy kỳ vọng |
| `tests/test_api/test_generate_stream.py` | test stage→done + lưu một phần |

**Trạng thái:** ✅ hoàn tất, đã test (203 → 207 pass tại thời điểm đó), ruff sạch, build OK.

---

## 4. Tool "Tạo slide bài giảng"

### 4.1. Thảo luận hướng đi (toolbox)
- Bàn về chuyển sang kiến trúc **tool nhỏ chuyên biệt** (mỗi tool 1 chức năng), tham khảo
  **MagicSchool.ai** (80+ tool) và **Eduaide.ai** (100+ loại tài liệu).
- Chốt: giữ "Sinh nhanh" làm **orchestrator** (AI điều phối tool), không xóa.
- Lọc danh mục tool hợp đề tài "sinh giáo án & học liệu"; ưu tiên các tool **Hóa + chuẩn VN**
  (kiểm cân bằng phương trình, câu hỏi 4 mức, ma trận đề) làm lợi thế cạnh tranh.

### 4.2. Xây Tool 2 — Tạo slide (kiến trúc 2 tầng)
- **Tầng ① (LLM):** giáo án → *slide plan* JSON (biến đổi sư phạm: 1 ý/slide, bullet ngắn,
  chi tiết để ở notes). `src/services/slides.py` — `generate_slide_plan`, `mock_slide_plan`.
- **Tầng ② (render):** ~~slide plan → .pptx (python-pptx) + 3 theme~~ → **ĐÃ BỎ** (pivot).

### 4.3. Pivot — tạo INPUT cho các AI tạo slide ngoài
Sau khi nghiên cứu input của **Gamma, MagicSlides, Plus AI, SlidesAI** (2 kiểu: *Paste/Import*
nhận **Markdown outline**; *Generate* nhận **prompt mô tả**), đổi hướng tool:
- Không tự render slide nữa — **sinh input dán-được** cho các app trên.
- `src/services/slides.py`: thêm `to_markdown()`, `to_prompt()`, `SLIDE_APPS`.
- Endpoints (`src/api/lesson/slides.py`): `POST /slide-plan` (trả thêm `markdown`/`prompt`/`apps`),
  `GET /slide-input`.
- FE: `SlideInputDialog.jsx` — hiện Markdown + Prompt (nút sao chép) + link mở app.

### 4.4. Hai lối vào tool
- **Trong Editor:** nút trong panel "Xuất & chia sẻ" (`ExportPanel.jsx`).
- **Ngoài Dashboard:** nút "Tạo slide" cạnh "Tạo bài học mới" → `SlidePickerDialog.jsx`
  (chọn bài) → mở `SlideInputDialog`.

### 4.5. Đang làm dở (chưa xong)
Theo yêu cầu mới: **bỏ hẳn .pptx**, **đổi tên nút** thành "Tạo slide bằng AI", và **làm lại
cách đưa input** (luồng 1-chạm: tự sao chép + mở app). → Mới xóa `export_pptx.py`, phần còn lại
chưa làm.

---

## 5. Danh sách file tạo/sửa trong phiên

**Tạo mới:**
- `docs/PRODUCT_REVIEW_HEAD_OF_AI.md` / `.html`
- `docs/SESSION_SUMMARY.md` (file này)
- `src/services/slides.py`
- `src/api/lesson/slides.py`
- `frontend/src/components/SlideInputDialog.jsx`
- `frontend/src/components/SlidePickerDialog.jsx`
- `tests/test_api/test_generate_stream.py`, `tests/test_api/test_slides.py`
- ~~`src/services/export_pptx.py`~~ (đã xóa khi pivot)

**Sửa:**
- `src/agents/graph.py`, `src/api/lesson/generate.py`, `src/api/lesson/__init__.py`,
  `src/models/schemas.py`, `requirements.txt`
- `frontend/src/api.js`, `frontend/src/pages/Editor.jsx`, `frontend/src/pages/Dashboard.jsx`,
  `frontend/src/components/GenerateProgress.jsx`, `frontend/src/components/ExportPanel.jsx`,
  `frontend/src/styles.css`

---

## 6. Việc còn lại

**Hoàn tất gỡ .pptx + đổi tên + làm lại cách đưa input — ✅ ĐÃ XONG** (xem mục Trạng thái
hiện tại). Tóm tắt: bỏ hẳn `build_pptx`/`export.pptx`/`python-pptx`, đổi nút "Tạo slide bằng
AI", dialog theo luồng 1-chạm (bấm app = chép input đúng loại + mở app). ruff/pytest/build đều
xanh.

**Định hướng xa hơn (đã bàn, chưa làm):**
- Tool 🧪 **kiểm cân bằng phương trình** (tất định, rủi ro #1).
- Các tool VN-đặc-thù: câu hỏi 4 mức, ma trận đề, rubric.
- Hợp nhất schema "sinh nhanh" ↔ "từng bước" (một pipeline).

---

## 7. Ghi chú vận hành
- **Test:** `APP_ENV=test python -m pytest -q` (chạy từ thư mục gốc repo).
- **Lint:** `python -m ruff check src tests`.
- **Build FE:** trong `frontend/`: `npx vite build`.
- Chưa commit gì — theo quy ước, bạn tự commit khi muốn.
