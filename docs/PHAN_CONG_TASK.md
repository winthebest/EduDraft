# 🧩 Phân công Task — EduDraft AI (2 thành viên)

> **Hướng chia: A — Chia theo chiều dọc tính năng.**
> Mỗi người *làm chủ* một luồng end-to-end (backend → frontend → test → deliverable) để giảm đụng độ git và mỗi người tự demo được phần của mình.
> Cập nhật: 15/06/2026 · Dự án: `AI20K-Build-Cohort-2/C2-App-019` · Căn cứ: **PRD v1.3** (2026-06-14)

---

## 0. Tình trạng theo PRD v1.3 (đọc trước khi chia)

PRD v1.3 xác nhận **"GĐ 0 — Nền lõi" đã phần lớn xong** (Auth, RAG semantic, generator giáo án + học liệu, checklist 13 tiêu chí, export DOCX, mock fallback). Việc còn lại để khớp **workflow 6 bước P0** là **6 FR của GĐ 1** — đây chính là phần chia cho 2 bạn ở **Mục 5**.

| Trạng thái | Ý nghĩa |
|---|---|
| ✅ Done | Đã có trong code, chỉ rà/giữ ổn định |
| ⚠️ Một phần | Có nền, cần làm thêm cho đủ yêu cầu PRD |
| ❌ Chưa làm | Phải build mới |

---

## 1. Nguyên tắc chung (áp dụng cho cả 2)

- **Khóa "hợp đồng" trước khi code song song:** không ai tự ý đổi `src/models/schemas.py` và `docs/API.md`. Muốn đổi → báo người kia, sửa cùng nhau.
- **Mỗi người 1 nhánh git riêng**, PR nhỏ, review chéo trước khi merge vào `main`.
- **Mỗi người sở hữu 1 "điểm wow" của demo** → cân về độ khó:
  - Bạn 1 → **vòng lặp checklist fail → regen → pass**.
  - Bạn 2 → **export DOCX công thức hiển thị đúng** (H₂SO₄, x², Δ, √).
- **CI phải xanh** trước mỗi lần merge (`pytest` + `ruff check src tests`).
- Cuối ngày cập nhật `WORKLOG.md` (ai làm gì) — mỗi người 1 dòng.
- ⚠️ **Vision (FR-02/03):** upload ảnh/PDF SGK cần **model có vision** (gpt-4o / Claude vision), `gpt-4o-mini` text hiện tại không đủ — chốt model trước khi làm.

---

## 2. Bảng phân công tổng quan

| Lớp | 👤 Bạn 1 — *"Generate & Review"* | 👤 Bạn 2 — *"Data, Export & Deploy"* |
|---|---|---|
| **Backend** | `src/agents/` (graph, state, nodes)<br>`services/generator.py`<br>`services/checklist.py`<br>`services/llm.py`<br>`services/mock_data.py` | `src/api/` (auth, lesson, deps, routes)<br>`src/storage/` (database, repositories)<br>`src/models/` (schemas, db_models)<br>`services/export_docx.py`, `services/chem.py`<br>`src/rag/` + `services/retrieval.py` |
| **Frontend** | `pages/Editor.jsx`<br>`components/Checklist.jsx` | `pages/Dashboard.jsx`, `LessonForm.jsx`, `Login.jsx`<br>`auth.jsx`, `api.js`, `components/Nav.jsx`, `Icon.jsx`, `styles.css` |
| **Tests** | `tests/test_agents/`<br>`tests/test_services/` | `tests/test_api/`<br>`tests/test_storage/`, `tests/test_rag/` |
| **FR GĐ 1** | FR-16, FR-03, FR-18 | FR-01, FR-02, FR-13 |
| **Demo / wow** | Kịch bản fail→pass<br>Đo & tối ưu thời gian generate | Deploy (Render + Vercel)<br>QA file DOCX, README + diagram |

---

## 3. Checklist chi tiết — 👤 Bạn 1 (Generate & Review)

### 3.1 Backend — pipeline sinh nháp (giữ phần đã có)
- [ ] ✅ Rà LangGraph `src/agents/graph.py`: nhánh retrieval, safety gate, vòng lặp regenerate chạy đúng.
- [ ] ✅ `services/generator.py`: prompt 3 nhóm (core / materials / quiz) gọn, ép JSON đúng schema.
- [ ] ✅ `services/checklist.py`: 13 tiêu chí ổn định — tiêu chí dùng cho kịch bản fail phải **fail tái lập** (test ≥ 3 lần).
- [ ] ✅ `services/llm.py` + `mock_data.py`: mock fallback chạy mượt khi không có API key.
- [ ] Đóng băng `prompt_version`, hạ `LLM_TEMPERATURE` ≈ 0 cho phần checker.

### 3.2 Backend — FR GĐ 1 (làm mới)
- [ ] **FR-16 ❌ Thư viện template CV 5512:** định nghĩa khung section bắt buộc + cho upload template trường + 1–2 giáo án mẫu làm few-shot exemplar.
- [ ] **FR-03 ⚠️ Sinh giáo án điền vào template đã chọn:** sửa `generator.generate_core` để bám khung template (phụ thuộc FR-16); đánh dấu low-confidence cho text trích từ ảnh.
- [ ] **FR-18 ❌ Tự nhận diện loại bài:** node/LLM đọc SGK → phân loại lý thuyết / có thí nghiệm → trả về để giáo viên xác nhận (kết quả liên kết safety gate FR-13).

### 3.3 Frontend — Editor + Checklist
- [ ] ⚠️ `pages/Editor.jsx`: hiển thị từng module, trạng thái "đang sinh / xong", sửa + lưu draft.
- [ ] ✅ `components/Checklist.jsx`: bảng pass ✅ / warn ⚠️ / fail ❌ + bằng chứng + gợi ý sửa.
- [ ] Nút **"Sinh lại"** / **"Kiểm tra lại"** → trạng thái lật fail → pass (điểm bán hàng số 1).
- [ ] **FR-18 (UI):** màn xác nhận loại bài AI đề xuất trước khi sinh.

### 3.4 Test
- [ ] `tests/test_agents/test_graph.py`: graph chạy đủ node, safety loop, regen loop + nhánh FR-18.
- [ ] `tests/test_services/test_services.py`: generator + checklist (kể cả nhánh mock).

### 3.5 Demo
- [ ] Chuẩn bị project demo: bài cố ý thiếu mục để checklist fail → áp fix → pass.
- [ ] Đo thời gian từng module (NFR-03 ≤ 60s, US-01 ≤ 90s end-to-end).

---

## 4. Checklist chi tiết — 👤 Bạn 2 (Data, Export & Deploy)

### 4.1 Backend — API, Data, Export, RAG (giữ phần đã có)
- [ ] ✅ `src/api/`: routes auth + lesson đúng `docs/API.md`.
- [ ] ✅ `src/api/deps.py`: Bearer token + DB session; mọi route lesson kiểm `owner_id`.
- [ ] ✅ `src/storage/` + `src/models/`: repositories CRUD + seed tài khoản demo.
- [ ] ✅ `services/export_docx.py` + `chem.py`: render DOCX, công thức đúng chỉ số dưới.
- [ ] ✅ `src/rag/` + `services/retrieval.py`: chunk → embed → ChromaDB → semantic top-k.

### 4.2 Backend — FR GĐ 1 (làm mới)
- [ ] **FR-01 ⚠️ Thêm trường form:** `bộ sách (KNTT/CTST/Cánh diều)`, `tên bài`, `số tiết` vào `schemas.py` + `db_models.py` + route create/update (⚠️ file dùng chung — báo Bạn 1).
- [ ] **FR-02 ⚠️ Upload ảnh/PDF SGK + vision:** endpoint nhận file, parse PDF / gọi vision LLM trích text, gắn project + owner. **Giáo viên xem & sửa text trước khi gen.**
- [ ] **FR-13 ⚠️ Enforce safety gate:** chặn `GET /export.docx` (hoặc đánh dấu không cho export final) khi checklist safety = fail.

### 4.3 Frontend — Auth, Dashboard, Form
- [ ] ✅ `pages/Login.jsx` + `auth.jsx`: đăng nhập, lưu token, 401 → về `/login`.
- [ ] ✅ `pages/Dashboard.jsx`: danh sách project + nút "Tạo bài mới".
- [ ] ⚠️ `pages/LessonForm.jsx`: thêm UI 3 trường mới (FR-01) + chỗ upload ảnh/PDF (FR-02).
- [ ] ✅ `api.js`, `components/Nav.jsx`, `Icon.jsx`, `styles.css`.

### 4.4 Test
- [ ] `tests/test_api/test_routes.py`: endpoint trả đúng shape, auth chặn đúng, FR-13 chặn export khi fail.
- [ ] `tests/test_storage/` + `tests/test_rag/`: repositories + chunking/ids/retriever imports.

### 4.5 Deploy & Deliverables
- [ ] Deploy backend (Render/Railway) bằng `Dockerfile`; check `GET /health`.
- [ ] Deploy frontend (Vercel); trỏ `VITE_API_URL`; thêm domain vào CORS.
- [ ] QA file DOCX: mở bằng Word **và** Google Docs, soát công thức + dấu tiếng Việt.
- [ ] Cập nhật `README.md` + `docs/architecture_diagram.md`.

---

## 5. Lộ trình GĐ 1 — 6 FR còn thiếu (theo PRD v1.3, mục 8.2)

Thứ tự ưu tiên theo phụ thuộc; chia cho 2 bạn làm song song theo đúng ranh giới Hướng A.

| # | FR | Tên | Trạng thái | 👤 Chủ trì | Ghi chú phụ thuộc |
|---|----|-----|-----------|-----------|-------------------|
| 1 | **FR-16** | Thư viện template CV 5512 | ❌ | 🔵 Bạn 1 | Làm trước — FR-03 phụ thuộc nó |
| 2 | **FR-01** | Form: bộ sách / tên bài / số tiết | ⚠️ | 🟡 Bạn 2 | Đụng `schemas.py` → báo Bạn 1 |
| 3 | **FR-02** | Upload ảnh/PDF SGK + vision | ⚠️ | 🟡 Bạn 2 | Cần chốt model vision |
| 4 | **FR-18** | Nhận diện loại bài + xác nhận | ❌ | 🔵 Bạn 1 | Dùng nguồn từ FR-02 |
| 5 | **FR-03** | Sinh giáo án điền vào template | ⚠️ | 🔵 Bạn 1 | Sau FR-16 |
| 6 | **FR-13** | Enforce safety gate (chặn export) | ⚠️ | 🟡 Bạn 2 | Dùng kết quả loại bài FR-18 |

> Cân tải: 🔵 Bạn 1 = 3 FR (FR-16, FR-18, FR-03) · 🟡 Bạn 2 = 3 FR (FR-01, FR-02, FR-13).
> Điểm giao cần phối hợp: **FR-18 (Bạn 1) → FR-13 (Bạn 2)** và **FR-02 (Bạn 2) → FR-03 (Bạn 1)**.

---

## 6. Việc làm chung (cả 2 cùng làm — chia đôi thời lượng)

| Việc | Bạn 1 | Bạn 2 |
|---|---|---|
| Diễn tập demo 5 phút (≥ 2 lần trên bản deploy) | Lời thoại generate + review | Lời thoại form + export + câu chốt |
| Quay video demo ≤ 5 phút | Quay màn / thao tác | Dựng + lồng tiếng |
| **Pitch deck** (`presentation/pitch_deck.pptx`) | Slide vấn đề + giải pháp + AI | Slide demo + kiến trúc + team |
| `JOURNAL.md` / `WORKLOG.md` / eval + `.ai-log/` | Phần AI/agent | Phần API/deploy |
| "Đánh thức" backend trước demo 10 phút | — | ✔ phụ trách |

---

## 7. Quy ước tránh xung đột (rất quan trọng)

1. **File dùng chung — sửa phải báo:** `schemas.py`, `db_models.py`, `routes.py`, `docs/API.md`, `styles.css`, `config.py`.
2. **Ranh giới FE:** Bạn 1 chỉ chạm `Editor.jsx` + `Checklist.jsx`; Bạn 2 giữ phần còn lại của `frontend/src/`.
3. **Ranh giới BE:** Bạn 1 không sửa `src/api/` & `src/storage/`; Bạn 2 không sửa `src/agents/` & generator/checklist.
4. **Khi cần đổi hợp đồng dữ liệu** (vd FR-01 thêm trường): mở 1 PR riêng nhỏ, 2 người cùng review rồi mới làm tiếp.

---

## 8. Định nghĩa "Hoàn thành" (DoD chung)

- [ ] Luồng 6 bước chạy: chọn template → form (bộ sách/tên bài/số tiết) → upload SGK + nhận diện loại bài → generate điền template + học liệu → checklist fail→pass + rà PTHH/an toàn → export DOCX.
- [ ] CI xanh (`pytest` + `ruff`).
- [ ] Bài thí nghiệm thiếu safety → **bị chặn export** (FR-13).
- [ ] Live URL hoạt động; `DEMO_MODE`/mock fallback cứu được demo khi API lỗi.
- [ ] Bản nháp đầu hiển thị ≤ 90s (US-01).
- [ ] Video + Pitch deck + README + diagram + journal/worklog đã cập nhật.
