# Báo cáo xây dựng EduDraft AI — Frontend & Backend

> Tài liệu này trình bày **những gì đã làm**, **lý do chọn cách làm**, và **lợi ích**
> cho phần frontend + backend của EduDraft AI (trợ lý sinh nháp giáo án Hóa học THCS).
> Nguồn yêu cầu: `MVP_EduDraft_AI_2_Tuan_V2.md` và `EduDraft_Architecture_theo_Chapter03.md`.

---

## 1. Tổng quan

EduDraft AI là **workflow product có kiểm soát** (không phải chatbot): giáo viên nhập
thông tin bài học → AI sinh bản nháp giáo án theo schema cố định → checklist chất lượng
→ chỉnh sửa trong editor → export DOCX.

Kiến trúc 3 tầng:

| Tầng | Công nghệ | Trách nhiệm |
|---|---|---|
| Frontend | React + Vite | 5 màn hình, gọi REST, không chứa business logic |
| Backend | FastAPI | Auth, CRUD, gọi Agent, checklist, export DOCX |
| AI Agent | LangGraph | Sinh draft theo schema, nhánh + vòng lặp tự kiểm |
| Dữ liệu | PostgreSQL (SQLAlchemy ORM) | users / lesson_projects / documents / drafts |

---

## 2. Backend (FastAPI + LangGraph)

### 2.1 Lớp dữ liệu — SQLAlchemy ORM + PostgreSQL

**Đã làm:** 4 model ORM (`src/models/db_models.py`), engine + seed tài khoản demo
(`src/storage/database.py`), repository mỏng tách query khỏi route
(`src/storage/repositories.py`).

- **Tại sao ORM:** model rõ ràng, query an toàn kiểu, dễ mở rộng/migrate sau.
- **Tại sao Postgres:** chạy bằng `docker compose up -d db` — không phải cài thủ công,
  tái lập môi trường dễ; sẵn sàng cho nhiều người dùng/đồng thời hơn SQLite.
- **Lợi ích:** thay đổi schema tập trung một nơi; route gọn; có thể đổi DB mà không
  sửa logic nghiệp vụ.

### 2.2 Hợp đồng API — Pydantic schemas

**Đã làm:** `src/models/schemas.py` định nghĩa toàn bộ request/response cho 12 endpoint;
schema `LessonDraft` khớp đúng mục 10 và tên trường trong `sample_data/`.

- **Tại sao:** 12 endpoint là **hợp đồng cố định** giữa frontend và backend (chốt Day 1).
- **Lợi ích:** frontend và backend phát triển song song không sợ lệch; validate input tự
  động; tài liệu Swagger sinh sẵn tại `/docs`.

### 2.3 Services

| Service | Vai trò | Lý do / lợi ích |
|---|---|---|
| `llm.py` | Gọi LLM OpenAI-compatible, ép JSON, retry 1 lần | Tách hạ tầng LLM khỏi nghiệp vụ; lỗi thì ném `LLMError` để fallback |
| `generator.py` | 3 nhóm call (core / học liệu / quiz), mỗi nhóm tự fallback mock | JSON mỗi call ngắn → ổn định, retry rẻ; demo được kể cả khi chưa có key |
| `mock_data.py` | Mock fallback theo từng call, sinh theo context | App luôn chạy được; không phụ thuộc mạng/API key |
| `retrieval.py` | RAG-lite: chunk theo heading + keyword matching | Đủ chứng minh grounding, không tốn hạ tầng vector DB (YAGNI) |
| `checklist.py` | 13 tiêu chí rule-based + tự tính 45 phút | Kết quả xác định, kiểm soát an toàn/đáp án; gắn nhóm để regenerate |
| `export_docx.py` + `chem.py` | Xuất DOCX, công thức hóa học hạ chỉ số đúng (H₂SO₄) | Deliverable quan trọng cho demo; đúng chuẩn trình bày môn Hóa |
| `security.py` | Hash mật khẩu + token (thư viện chuẩn) | Auth demo an toàn vừa đủ, không thêm dependency |

### 2.4 AI Agent — LangGraph có nhánh + vòng lặp

**Đã làm:** `src/agents/` dựng graph đúng sơ đồ chapter-03:
`validate → (retrieve nếu có tài liệu) → core → safety gate → học liệu → quiz → merge →
checklist → (regenerate nếu còn fail, tối đa 2 lần)`.

- **Tại sao không chain tuyến tính:** chapter-03 nói LangGraph chỉ xứng đáng khi có
  **nhánh + loop**. Ta thêm: nhánh retrieval có điều kiện, **safety gate** (bài thí
  nghiệm thiếu `safety_notes` → quay lại core), **vòng lặp checklist** (còn `fail` sửa
  được → regenerate đúng nhóm module thiếu).
- **Lợi ích:** chất lượng output cao hơn (tự sửa), an toàn được ép buộc, và việc dùng
  LangGraph được biện minh đúng tiêu chí chấm.

### 2.5 API routes (12 endpoint)

`src/api/` gồm auth (login/logout), projects CRUD, documents, generate, draft (GET/PUT),
checklist, export.docx. Có dependency `get_current_user` (token demo) và `get_db`.

- **Lợi ích:** phân tách rõ; mọi project gắn owner; export trả file đúng MIME để tải về.

---

## 3. Frontend (React + Vite)

**Đã làm:** SPA 5 màn — Login, Dashboard, Lesson Form, Editor, (Export nằm trong Editor).
Client REST có token (`src/api.js`), context auth (`src/auth.jsx`), router + guard.

- **Tại sao React + Vite:** component tái sử dụng, state/router gọn, dev nhanh nhờ HMR,
  build nhẹ; quen thuộc với nhà tuyển dụng.
- **Tại sao Vite proxy `/api`:** dev không cần cấu hình CORS; cùng origin → đơn giản.
- **Lợi ích:** UI tách backend rõ ràng, dễ polish, dễ deploy tách domain bằng `VITE_API_URL`.

### Điểm nghiệp vụ nổi bật trên UI
- Editor sửa **từng module**, module phức tạp (worksheet/quiz/answer_key) sửa qua JSON có
  kiểm tra hợp lệ tại chỗ; tiến trình 45 phút sửa bằng bảng có nút thêm/xóa bước.
- Panel checklist bên phải hiển thị pass/warn/fail + evidence + gợi ý sửa.
- Cảnh báo rõ: nội dung thí nghiệm/đáp án cần giáo viên kiểm tra; cảnh báo khi dùng mock.

---

## 4. Nâng cấp UI/UX (Design System)

Áp dụng skill thiết kế cho sản phẩm **education SaaS / productivity**:

| Hạng mục | Lựa chọn | Lý do | Lợi ích |
|---|---|---|---|
| Phong cách | Micro-interactions | Hợp công cụ năng suất | Phản hồi tức thì, cảm giác mượt |
| Màu | Teal `#0D9488` + cam CTA `#F97316` | Tin cậy (giáo dục) + nổi bật hành động | Phân cấp thị giác rõ, contrast ≥ 4.5:1 |
| Font | Plus Jakarta Sans | Sạch, hiện đại, B2B | Dễ đọc, chuyên nghiệp |
| Icon | SVG Lucide-style (bỏ hết emoji) | Emoji không đồng nhất, render khác nhau | Nét sắc, đồng bộ, scale theo màu |

**Accessibility & responsive:** focus ring rõ (`:focus-visible`), touch target ≥ 44px,
`aria-label` cho nút chỉ-icon, label gắn `htmlFor`, tôn trọng `prefers-reduced-motion`,
3 breakpoint (≤560 / ≤960 / desktop), skeleton loading thay vì màn trống.

- **Lợi ích tổng:** giao diện chuyên nghiệp, nhất quán, dùng được bằng bàn phím, không vỡ
  trên mobile, demo thuyết phục hơn.

---

## 5. Hạ tầng & cấu hình

| Việc | Đã làm | Tại sao / lợi ích |
|---|---|---|
| PostgreSQL | Thêm service `db` (postgres:16) vào `docker-compose.yml`, healthcheck, volume | Chạy 1 lệnh là có DB; container backend tự nối host `db` |
| Wire LLM | Dùng `langchain-openai` (OpenAI-compatible), `DEFAULT_MODEL=gpt-4o-mini` | Khớp key OpenAI; ra output thật khi có key hợp lệ |
| Ưu tiên `.env` | `load_dotenv(override=True)` (bỏ qua khi test) | Key trong `.env` thắng biến môi trường OS cũ/sai |
| Mock fallback | Mỗi nhóm call tự fallback khi lỗi | App luôn chạy/demo được dù chưa có key, tiết kiệm chi phí |

---

## 6. Kiểm thử & chất lượng

- **15 test** (`pytest`): API (auth, CRUD, generate, draft, export), graph, services
  (chem subscript, retrieval, checklist, export). Tất cả pass.
- **Ruff** lint sạch.
- Test ép dùng mock (đặt `APP_ENV=test`), dùng SQLite tạm → nhanh, không gọi mạng,
  không đụng DB thật.
- **Lợi ích:** đổi code yên tâm có lưới an toàn; CI chạy ổn định, không phụ thuộc API key.

---

## 7. Cách chạy nhanh

```bash
# Backend
pip install -r requirements.txt
docker compose up -d db          # bật PostgreSQL
uvicorn src.main:app --reload    # http://localhost:8000  (demo@edudraft.ai / demo123)

# Frontend (terminal khác)
cd frontend
npm install
npm run dev                      # http://localhost:5173
```

Chi tiết: `EduDraft_RUN.md`.

---

## 8. Phân tích lựa chọn công nghệ — so sánh phương án

Mỗi quyết định nêu **lý do chọn**, **mức độ phù hợp với hệ thống**, và **so sánh ưu/nhược
với phương án khác** (✅ = đã chọn).

### ① Dạng sản phẩm — Workflow có kiểm soát

| Phương án | Ưu điểm | Nhược điểm |
|---|---|---|
| Chatbot streaming (mẫu chapter-03) | Quen thuộc, hỏi–đáp linh hoạt | Output tự do khó kiểm soát cấu trúc/an toàn, khó export |
| ✅ Workflow form→generate→editor→checklist→export | Output theo schema, kiểm tra được, dễ export DOCX | Kém linh hoạt hỏi–đáp |

**Phù hợp:** giáo viên cần bản nháp có cấu trúc và an toàn để sửa tiếp → workflow khớp nhu cầu.

### ② Điều phối AI — LangGraph 3 call + nhánh + loop

| Phương án | Ưu điểm | Nhược điểm |
|---|---|---|
| 1 call trả toàn bộ JSON | Đơn giản | JSON dài dễ cắt cụt, retry làm lại tất cả |
| Chain tuyến tính 3 call | JSON ngắn hơn | Không nhánh/loop, không tận dụng LangGraph |
| ✅ LangGraph 3 node + retrieval điều kiện + safety gate + checklist loop | Ổn định, retry rẻ, tự sửa, ép an toàn | Nhiều code orchestration, latency cao hơn |

**Phù hợp:** cần retry rẻ từng phần + ép safety + chương trình yêu cầu LangGraph; nhánh/loop
biện minh đúng tiêu chí chapter-03.

### ③ Grounding — RAG-lite keyword

| Phương án | Ưu điểm | Nhược điểm |
|---|---|---|
| Không grounding | Nhanh | Dễ bịa, không bám SGK |
| Vector DB + embedding (Chroma/pgvector) | Truy xuất ngữ nghĩa tốt | Tốn setup, rủi ro trễ, thừa cho corpus nhỏ |
| ✅ Chunk theo heading + keyword | Gần như 0 hạ tầng, đủ demo grounding | Kém semantic |

**Phù hợp:** corpus nhỏ, MVP 2 tuần (YAGNI); nâng cấp chỉ cần thay node `retrieve`.

### ④ Cơ sở dữ liệu — PostgreSQL + SQLAlchemy ORM

| Phương án | Ưu điểm | Nhược điểm |
|---|---|---|
| sqlite3 thuần | Không thêm dependency | Tự viết SQL, khó mở rộng |
| SQLAlchemy + SQLite | Nhẹ, có ORM | Concurrency kém, không hợp nhiều người dùng |
| ✅ SQLAlchemy + PostgreSQL (Docker) | ORM + concurrency, sẵn production | Cần server DB (giải bằng docker-compose) |

**Phù hợp:** nhiều giáo viên dùng đồng thời; ORM giữ logic gọn; Docker giúp tái lập 1 lệnh.

### ⑤ Frontend — React + Vite

| Phương án | Ưu điểm | Nhược điểm |
|---|---|---|
| Vanilla HTML/JS | Không build step | Code dài, khó tái sử dụng/state |
| ✅ React + Vite (SPA) | Component, HMR, build nhẹ, router/state gọn | Thêm build step |
| Next.js | SSR/routing mạnh, tốt SEO | Thừa cho app nội bộ, nặng hơn cần thiết |

**Phù hợp:** EduDraft là dashboard sau đăng nhập, không cần SEO/SSR → SPA là vừa đủ.

### ⑥ Tích hợp LLM — OpenAI thật + mock fallback per-call

| Phương án | Ưu điểm | Nhược điểm |
|---|---|---|
| Chỉ mock | Rẻ, ổn định | Không có giá trị AI thật |
| Chỉ gọi thật | Output thật | Vỡ khi thiếu key/lỗi mạng, tốn token khi dev |
| ✅ Gọi thật + fallback mock từng nhóm | Chạy mọi lúc; có output thật khi có key | Phải viết thêm lớp fallback |

**Phù hợp:** demo/CI không phụ thuộc key; nâng cấp thật chỉ bằng cách điền key vào `.env`.

### ⑦ Icon & nhận diện — Inline SVG + Plus Jakarta Sans + teal/cam

| Phương án | Ưu điểm | Nhược điểm |
|---|---|---|
| Emoji | Nhanh | Render khác nhau theo OS, thiếu chuyên nghiệp |
| Icon font (FontAwesome) | Kho icon lớn | Asset nặng, dễ chớp font (FOUT) |
| ✅ Inline SVG Lucide-style | Nhẹ, theo `currentColor`, đồng bộ, sắc nét | Tự khai báo path |

**Phù hợp:** sản phẩm giáo dục cần chuyên nghiệp & nhất quán; teal tin cậy + cam nổi bật CTA,
contrast ≥ 4.5:1, hỗ trợ accessibility.

### ⑧ Định dạng export — DOCX (python-docx)

| Phương án | Ưu điểm | Nhược điểm |
|---|---|---|
| ✅ DOCX (python-docx) | File Word quen thuộc, sửa tiếp, hạ chỉ số đúng (H₂SO₄) | Layout cơ bản |
| HTML → PDF | Trình bày đẹp | Không sửa được, không phải định dạng GV quen |
| PPTX đầy đủ | Hợp trình chiếu | Ngoài phạm vi MVP |

**Phù hợp:** giáo viên cần file Word để nộp và chỉnh sửa tiếp — deliverable quan trọng nhất.

---

## 9. Tóm tắt quyết định cốt lõi

1. **Workflow product, không chatbot** → output có cấu trúc, kiểm soát được an toàn/đáp án.
2. **LangGraph có nhánh + loop** → tự sửa chất lượng, biện minh đúng tiêu chí.
3. **3 call + mock fallback per-call** → ổn định, demo được mọi lúc.
4. **RAG-lite keyword** → đủ grounding, giữ buffer thời gian (YAGNI).
5. **React + Vite tách backend** → UI linh hoạt, dễ polish & deploy.
6. **Design system teal/orange + SVG + a11y** → chuyên nghiệp, nhất quán, tiếp cận được.
7. **Postgres qua Docker + `.env` ưu tiên** → môi trường tái lập, cấu hình rõ ràng.
