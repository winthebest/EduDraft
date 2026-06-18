# 🧪 EduDraft AI

> Trợ lý sinh **nháp giáo án Hóa học THCS** — nhập bối cảnh lớp học, AI sinh ra giáo án + học liệu + quiz, kèm checklist chất lượng và export ra file Word (.docx).

**EduDraft AI** giúp giáo viên Hóa học THCS soạn nhanh một bộ giáo án hoàn chỉnh: tiến trình bài dạy, học liệu (worksheet), bộ câu hỏi kiểm tra + đáp án, gợi ý phân hóa và bài tập về nhà. Toàn bộ được sinh tự động qua một **agent LangGraph**, sau đó chấm bằng **checklist 13 tiêu chí rule-based** để giáo viên rà soát trước khi xuất bản.

> 🎓 Dự án thuộc **VinUni AI20K Build Phase — Cohort 2** (`AI20K-Build-Cohort-2/C2-App-019`).

---

## ✨ Tính năng chính

| Tính năng | Mô tả |
|-----------|-------|
| 📝 **Quản lý project bài học** | Tạo/sửa bài học với bối cảnh: khối lớp, thời lượng, mục tiêu, loại bài, trình độ HS, thiết bị/hóa chất sẵn có. |
| 📚 **RAG (semantic)** | Dán tài liệu nguồn (SGK, tài liệu tham khảo); agent chunk + embed + semantic search top-k qua ChromaDB để bám sát nội dung. |
| 🤖 **Sinh nháp qua LangGraph** | Agent sinh giáo án theo 3 nhóm (core → học liệu → quiz), có **safety gate** và **vòng lặp regenerate** theo checklist. |
| ✅ **Checklist chất lượng** | 13 tiêu chí pass/warn/fail (mục tiêu, warm-up, an toàn thí nghiệm, thời lượng…) kèm bằng chứng + gợi ý sửa. |
| ✏️ **Editor** | Sửa từng module trong giao diện; checklist tự tính lại khi lưu. |
| 📄 **Export DOCX** | Xuất giáo án ra Word, công thức hóa học hiển thị đúng chỉ số dưới (vd H₂SO₄). |
| 🪶 **Chạy không cần API key** | Không có/khi gọi LLM lỗi → tự rơi về **mock fallback** để demo vẫn chạy được. |

---

## 🏗 Kiến trúc tổng quan

```
Frontend (React + Vite)  ── api.js, HttpOnly cookie auth
        │  HTTP/REST  (/api/v1)
        ▼
FastAPI  routes.py ── auth · lesson · document · template ──────────────┐
        │                    │              │                            │
        │                    │              ▼                            ▼
        │                    │      ingest (pypdf + vision OCR)   SQLAlchemy 2.0
        │                    │                                    SQLite / Postgres
        │                    ▼                                    (users, lesson_projects,
        │           classify (FR-18 loại bài)                      documents, drafts)
        ▼
LangGraph generator ─────────────────────────► OpenAI-compatible LLM (chat + vision)
 validate → [retrieve] → core → [safety loop]            ▲   (lỗi → mock fallback)
  → materials → quiz → merge → checklist → [regen]       │
        │                                                │
        ├──► RAG: chunk → embed (SentenceTransformer) → ChromaDB → top-k
        │
        └──► checklist rule-based (13 tiêu chí) ──► export DOCX
```

### 📐 Sơ đồ kiến trúc

**Components — các thành phần & quan hệ:**

![Sơ đồ components](docs/diagrams/01-components.png)

**Data flow — luồng dữ liệu tạo & sinh nháp giáo án:**

![Sơ đồ data flow](docs/diagrams/02-dataflow.png)

> Xem thêm: [LangGraph agent graph](docs/diagrams/03-agent-graph.png) · [Deployment](docs/diagrams/04-deployment.png). Nguồn mermaid (`.mmd`) nằm trong [`docs/diagrams/`](docs/diagrams/).

Chi tiết: xem [`ARCHITECTURE.md`](ARCHITECTURE.md), [`docs/API.md`](docs/API.md) và [`docs/RAG.md`](docs/RAG.md).

---

## ⚡ Quick Start

### 1. Backend (FastAPI)

```bash
# Cài deps (lần đầu)
pip install -r requirements.txt

# Cấu hình môi trường
cp .env.example .env      # (tùy chọn) thêm OPENAI_API_KEY để có output thật

# Chạy server — port 8000
uvicorn src.main:app --reload
```

- App **tự tạo bảng và seed tài khoản demo** khi khởi động.
- Mặc định dùng **SQLite** (`data/edudraft.db`). Muốn dùng Postgres: `docker compose up -d db` rồi đặt `DATABASE_URL` tương ứng trong `.env`.
- Kiểm tra nhanh: `GET http://localhost:8000/health` · Swagger UI: `http://localhost:8000/docs`

**Tài khoản demo:** `demo@edudraft.ai` / `demo123`

### 2. Frontend (React + Vite)

```bash
cd frontend
npm install     # lần đầu
npm run dev     # mở http://localhost:5173
```

Dev server proxy `/api` và `/health` sang backend `:8000` — không cần cấu hình CORS khi dev. Khi deploy tách domain, đặt `VITE_API_URL` trỏ tới backend.

### 3. Luồng demo end-to-end

1. Đăng nhập bằng tài khoản demo.
2. Dashboard → **Tạo bài mới** → nhập thông tin + (tùy chọn) dán tài liệu nguồn.
3. **Tạo & sinh nháp** → Editor; generator chạy LangGraph + checklist.
4. Sửa từng module → **Lưu draft** (checklist tự tính lại).
5. **Export DOCX**.

---

## ⚙️ Cấu hình (.env)

| Biến | Mặc định | Ý nghĩa |
|------|----------|---------|
| `APP_ENV` | `development` | `development` / `production` / `test` |
| `OPENAI_API_KEY` | _(trống)_ | Key trống/placeholder → dùng **mock fallback**. |
| `DEFAULT_MODEL` / `MODEL_NAME` | `gpt-4o-mini` | Model LLM (OpenAI-compatible). |
| `OPENAI_BASE_URL` | _(trống)_ | Đặt khi dùng provider OpenAI-compatible khác. |
| `LLM_TEMPERATURE` | `0.4` | Nhiệt độ sinh. |
| `MAX_REGENERATE` | `2` | Số lần tối đa graph regenerate khi checklist còn fail. |
| `DATABASE_URL` | `sqlite:///./data/edudraft.db` | DB connection string. |
| `CORS_ORIGINS` | `http://localhost:5173,...` | Origin được phép (phân tách bằng dấu phẩy). |
| `AUTH_COOKIE_SECURE` | `false` dev / `true` production | Bật cờ Secure cho cookie đăng nhập. |
| `AUTH_COOKIE_SAMESITE` | `lax` | Đặt `none` khi frontend/backend khác site và dùng HTTPS. |

> Endpoint `GET /api/v1/status` cho biết `model` đang dùng và `llm_available`.

---

## 🧪 Test & Lint

```bash
pytest                    # test API, graph, services
ruff check src tests      # lint
```

**Bằng chứng đánh giá thủ công (Eval Evidences):** xem [`eval/EVAL_EVIDENCES.md`](eval/EVAL_EVIDENCES.md) — 5 manual test case (happy path, xử lý lỗi PDF/OCR, mock fallback, phân loại FR-18, export DOCX). Screenshot lưu tại `eval/screenshots/`.

---

## 🗂 Cấu trúc dự án

```
src/
├── api/             # FastAPI routes
│   ├── auth_routes.py     # register / login / logout
│   ├── lesson_routes.py   # projects, documents, classify, generate, draft, checklist, export
│   ├── document_routes.py # POST /documents/extract-pdf (trích text PDF, chưa lưu)
│   ├── template_routes.py # GET /templates (khung CV 5512)
│   ├── deps.py            # DB session + current user (JWT cookie/Bearer fallback)
│   └── routes.py          # gộp router dưới /api/v1 + GET /status
├── agents/          # LangGraph generator
│   ├── graph.py           # build graph + run_generator()
│   ├── state.py           # GenState (TypedDict)
│   └── nodes/lesson_nodes.py  # validate/retrieve/core/materials/quiz/merge/checklist/regen
├── services/        # business logic
│   ├── generator.py       # gọi LLM sinh từng nhóm (+ mock fallback)
│   ├── classify.py        # FR-18 — đề xuất loại bài (lý thuyết / thực hành)
│   ├── ingest.py          # FR-02 — trích text PDF (pypdf) + vision OCR cho PDF scan
│   ├── templates.py       # thư viện khung giáo án (CV 5512)
│   ├── retrieval.py       # adapter mỏng → src/rag (giữ shape dict cũ cho graph/API)
│   ├── checklist.py       # 13 tiêu chí rule-based
│   ├── mock_data.py       # dữ liệu mock khi không có API key
│   ├── export_docx.py     # render giáo án ra .docx
│   ├── chem.py            # format công thức hóa học (subscript)
│   ├── llm.py             # client LLM (call_json / call_vision)
│   └── security.py        # hash password + JWT helpers
├── rag/             # RAG semantic: chunking, embeddings, vector_store (Chroma), retriever
├── models/          # schemas.py (Pydantic) + db_models.py (SQLAlchemy)
├── storage/         # database.py + repositories.py
├── config.py        # Pydantic Settings
└── main.py          # app entry point
frontend/            # React + Vite (Dashboard / Editor / LessonForm)
tests/               # pytest (test_api, test_agents, test_services)
docs/                # tài liệu (API.md, RAG.md, guide/, kiến trúc, wireframe)
```

---

## 🛠 Tech Stack

| Layer | Công nghệ |
|-------|-----------|
| AI Agent | LangGraph + LangChain |
| Backend | FastAPI + Uvicorn |
| LLM | OpenAI `gpt-4o-mini` (OpenAI-compatible) |
| Frontend | React + Vite |
| Database | SQLite (dev) / PostgreSQL (qua docker-compose) |
| ORM | SQLAlchemy 2.0 |
| Export | python-docx |
| Testing | pytest |

---

## 📄 License

MIT — sử dụng tự do cho mục đích giáo dục.
