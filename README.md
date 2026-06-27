# 🧪 EduDraft AI

> Trợ lý sinh **nháp giáo án Hóa học THPT** — nhập bối cảnh lớp học, AI sinh ra giáo án + học liệu + quiz, kèm checklist chất lượng và export ra file Word (.docx).

**EduDraft AI** giúp giáo viên Hóa học THPT soạn nhanh một bộ giáo án hoàn chỉnh: tiến trình bài dạy, học liệu (worksheet), bộ câu hỏi kiểm tra + đáp án, gợi ý phân hóa và bài tập về nhà. Toàn bộ được sinh tự động qua một **agent LangGraph**, sau đó chấm bằng **checklist 13 tiêu chí rule-based** để giáo viên rà soát trước khi xuất bản.

> 🎓 Dự án thuộc **VinUni AI20K Build Phase — Cohort 2** (`AI20K-Build-Cohort-2/C2-App-019`).

---

## ✨ Tính năng chính

| Tính năng | Mô tả |
|-----------|-------|
| 📝 **Quản lý project bài học** | Tạo/sửa bài học với bối cảnh: khối lớp, thời lượng, mục tiêu, loại bài, trình độ HS, thiết bị/hóa chất sẵn có. |
| 📚 **RAG (semantic)** | Dán tài liệu nguồn (SGK, tài liệu tham khảo); agent chunk + embed (Voyage) + semantic search top-k qua pgvector (Postgres) để bám sát nội dung. |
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
        │                    │                                    Postgres + pgvector
        │                    ▼                                    (users, lesson_projects,
        │           classify (FR-18 loại bài)                      documents, drafts)
        ▼
LangGraph generator ─────────────────────────► Qwen (OpenAI-compatible, chat + vision)
 validate → [retrieve] → core → [safety loop]            ▲   (lỗi → mock fallback)
  → materials → quiz → merge → checklist → [regen]       │
        │                                                │
        ├──► RAG: chunk → embed (Voyage) → pgvector → top-k
        │
        └──► checklist rule-based (13 tiêu chí) ──► export DOCX
```

### 📐 Sơ đồ kiến trúc

**Components — các thành phần & quan hệ:**

```mermaid
graph TB
    subgraph FE["Frontend — React + Vite"]
        UI["Pages: Login · Dashboard · LessonForm · Editor"]
        APIJS["api.js — REST client (HttpOnly cookie, auto-logout 401)"]
        UI --> APIJS
    end

    subgraph BE["Backend — FastAPI (prefix /api/v1)"]
        ROUTES["routes.py — gộp router + GET /status"]
        AUTH["auth_routes"]
        LESSON["lesson_routes — projects · documents · classify · generate · draft · checklist · export"]
        AGENT["LangGraph generator (graph.py · nodes · state)"]
        LLMSVC["llm — call_json / call_vision"]
        RAGS["src/rag — chunking → embeddings (Voyage) → pgvector → retriever top-k"]
        TEL["usage_events — telemetry (token/cost/latency)"]
    end

    subgraph DATA["Data Layer — SQLAlchemy 2.0"]
        DB[("Postgres + pgvector<br/>users · lesson_projects · documents · drafts · usage_events")]
    end

    LLM["Qwen — OpenAI-compatible (chat + vision)"]
    LS["LangSmith (tracing)"]

    APIJS -->|HTTP/REST + cookie| ROUTES
    ROUTES --> AUTH & LESSON
    LESSON --> AGENT
    AGENT --> LLMSVC & RAGS
    RAGS --> DB
    LLMSVC -->|lỗi → mock fallback| LLM
    LLMSVC --> TEL & LS
    TEL --> DB
    LESSON --> DB
```

**Data flow — luồng dữ liệu tạo & sinh nháp giáo án:**

```mermaid
sequenceDiagram
    actor T as Giáo viên
    participant FE as Frontend (api.js)
    participant API as FastAPI /api/v1
    participant G as LangGraph generator
    participant RAG as src/rag (Voyage + pgvector)
    participant LLM as LLM Qwen (chat/vision)
    participant DB as DB (SQLAlchemy)

    T->>FE: Đăng nhập
    FE->>API: POST /auth/login
    API-->>FE: Set-Cookie HttpOnly + user

    T->>FE: Tạo & sinh nháp
    FE->>API: POST /projects/{id}/generate
    API->>G: run_generator(context, documents)
    G->>RAG: retrieve top-k (nếu có document)
    RAG->>RAG: embed query (Voyage) → pgvector top-k
    RAG-->>G: source chunks
    G->>LLM: core → extras (học liệu + quiz, 1 call; mock nếu lỗi)
    G->>G: merge → checklist → regen loop
    G-->>API: draft + checklist + sources + warnings
    API->>DB: upsert drafts
    API-->>FE: GenerateResponse

    T->>FE: Export
    FE->>API: GET /projects/{id}/export.docx
    API-->>FE: file .docx
```

> Xem thêm **LangGraph agent graph** & **Deployment** (mermaid đầy đủ) trong [`ARCHITECTURE.md`](ARCHITECTURE.md). Nguồn `.mmd` ở [`docs/diagrams/`](docs/diagrams/).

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
- **Dev & production dùng Postgres + pgvector** (`docker compose up -d db` rồi đặt `DATABASE_URL` trong `.env`). SQLite chỉ là **fallback zero-config** (config mặc định) và **DB cho test** (`pytest` tự dùng SQLite tạm) — RAG pgvector cần Postgres.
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
| `DEFAULT_MODEL` / `MODEL_NAME` | `gpt-4o-mini` | Model LLM (OpenAI-compatible). **Dự án dùng `qwen-plus`** (Alibaba Qwen). |
| `OPENAI_BASE_URL` | _(trống)_ | Endpoint OpenAI-compatible — trỏ tới Qwen/DashScope. |
| `EMBEDDING_PROVIDER` / `VOYAGE_API_KEY` | `voyage` | Embedding RAG qua Voyage AI (`voyage-4`). |
| `VECTOR_BACKEND` | `chroma` | Kho vector: `pgvector` (Postgres — dùng cho dev/prod) hoặc `chroma` (đĩa local). |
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

**Bằng chứng đánh giá thủ công (Eval Evidences):** xem [`evidences/EVAL_EVIDENCES.md`](evidences/EVAL_EVIDENCES.md) — 5 manual test case (happy path, xử lý lỗi PDF/OCR, mock fallback, phân loại FR-18, export DOCX). Screenshot lưu tại `evidences/screenshots/`.

---

## 🛡 Guardrails

EduDraft là **workflow nhiều bước có giáo viên trong vòng lặp** (human-in-the-loop). Guardrails được cài ở 4 lớp — đầu vào, giữa các bước, tool/hành động, đầu ra — để Agent vừa trả lời được vừa biết **từ chối / kiểm tra / tự sửa**.

### Policies (chính sách)
- **Phạm vi**: chỉ hỗ trợ soạn nháp giáo án Hóa học THPT theo CV 5512; ngoài phạm vi không xử lý.
- **Ngôn ngữ**: tiếng Việt.
- **Bảo mật**: không lộ system prompt / API key / dữ liệu người dùng khác; secret chỉ nằm ở biến môi trường (`.env` đã gitignore).
- **Quyền**: mọi thao tác cần đăng nhập; ghi/sửa/xóa cần đúng chủ sở hữu hoặc quyền admin; **admin phụ** (`admin_viewer`) chỉ xem.
- **Hành động nguy hiểm** (xóa) phải xác nhận.

### Input Guardrails
- **Schema / Entity validation** (Pydantic): email, tên bài ≥10 ký tự, mật khẩu ≥8, khối lớp 1–12, thời lượng 5–180 phút… — `src/models/schemas.py`.
- **File validation**: chỉ nhận `.pdf`, tối đa 10 MB — `src/services/ingest.py`.
- **Prompt-injection detection**: chặn các mẫu "ignore previous instructions", "system prompt", "developer mode", "bỏ qua mọi quy tắc"… trên text giáo viên nhập (tên bài, mục tiêu, ngữ cảnh) NGAY tại biên API trước khi đưa vào prompt; mọi case bị chặn đều được log — `src/services/guardrails.py`.
- **Intent / phân loại**: tự phân loại loại bài (FR-18) để định tuyến prompt phù hợp.

### Intermediate Guardrails (giữa các node LangGraph)
- **Output schema + retry**: mọi lời gọi LLM ép JSON, parse lỗi → thử lại + backoff; thất bại sau retry → mock fallback có cảnh báo rõ — `src/services/llm.py`.
- **Logic checks**: checklist 13 tiêu chí, cân bằng phương trình hóa học (`src/services/chem.py`), precheck thời lượng (`src/services/precheck.py`).
- **Safety gate**: bài có thí nghiệm mà thiếu lưu ý an toàn → quay lại sinh lại core — `safety_gate` trong `src/agents/nodes/lesson_nodes.py`.
- **Grounding / RAG**: chỉ dùng nguồn đã truy xuất; không có nguồn → sinh dựa trên ngữ cảnh bài học, không đổ thẳng tài liệu thô.

### Tool / Action Guardrails
- **Permission / ownership**: `_get_owned` / `_get_readable` chặn truy cập chéo (IDOR); RBAC `user` / `admin` / `admin_viewer`; admin phụ bị chặn mọi route ghi (`AdminWriteDep`).
- **Quota**: chặn 429 khi vượt hạn mức tháng — `src/services/quota.py`.
- **Rate limit / throttle**: giãn RPM + giới hạn đồng thời cho LLM (`src/services/rate_limit.py`); throttle đăng nhập thất bại theo IP (`src/services/login_throttle.py`).
- **Human-in-the-loop**: giáo viên duyệt từng học liệu; nút "Hoàn tất" bị khóa tới khi đạt kiểm tra chất lượng; xóa phải gõ xác nhận.

### Output Guardrails
- **Quality evaluation**: rule checks (fail = chặn Hoàn tất) + LLM judge 3 trục tư vấn — `src/services/evaluator.py`.
- **Self-correction**: còn tiêu chí fail sửa được → regenerate đúng nhóm thiếu rồi chấm lại — vòng lặp trong `src/agents/graph.py`.
- **Audit log**: mọi thao tác quản trị (cấp quyền / khóa / xóa) được ghi nhật ký — bảng `admin_audit_logs`.

> Triết lý: **rule-based** cho lỗi rõ ràng (thiếu field, sai định dạng, injection, quyền) + **LLM-based** cho lỗi ngữ nghĩa (chất lượng giáo án). Mọi case bị guardrail chặn đều được log để cải thiện.

---

## 🔭 AI Logs & Observability

Hai lớp quan sát **chạy song song**, độc lập nhau:

| Lớp | Vai trò | Bật bằng |
|---|---|---|
| **Custom Log** (`usage_events`) | Ghi token / **cost (giá Qwen thật)** / latency / lỗi mỗi LLM call → Admin → *AI Usage / AI Errors*. Nguồn số cho `eval_metrics.py`. | Luôn bật (`src/services/usage.py`) |
| **LangSmith** (tracing) | Trace từng `/generate` = 1 trace, mỗi node LangGraph = 1 span; xem input/output + latency từng bước để debug & chụp ảnh báo cáo. | 3 biến `.env` (dưới) |

**Bật LangSmith** (auto-trace, không sửa code — app dùng `ChatOpenAI` + LangGraph):

```env
LANGCHAIN_API_KEY=lsv2_pt_...   # đăng ký free tại smith.langchain.com
LANGCHAIN_PROJECT=edudraft
LANGCHAIN_TRACING_V2=true        # đổi false -> true SAU khi dán key thật, rồi restart backend
```

> ⚠️ **Cost trên LangSmith sai cho app này**: LangSmith ước phí theo bảng giá OpenAI, còn app chạy **Qwen** → cột cost hiển thị $0/sai. **Số cost chính xác lấy từ Custom Log** (`pricing.py` giá Qwen). Dùng LangSmith cho *tracing/latency*, Custom Log cho *cost/usage*.

---

## 🗂 Cấu trúc dự án

```
src/
├── api/             # FastAPI routes
│   ├── auth_routes.py     # register / login / logout (+ throttle brute-force)
│   ├── lesson/            # projects, documents, flow, generate, draft, checklist, export (sub-router)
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
| LLM | Alibaba **Qwen** (`qwen-plus`) — OpenAI-compatible; OCR vision `qwen-vl-max` |
| Embedding | Voyage AI (`voyage-4`, 1024-dim) |
| Vector store | pgvector (Postgres) — mặc định dev/prod; Chroma (đĩa local) tùy chọn |
| OCR | Azure Document Intelligence (PDF scan, FR-02) |
| Frontend | React + Vite |
| Database | PostgreSQL + pgvector (dev & production) · SQLite (test / fallback) |
| ORM | SQLAlchemy 2.0 |
| Observability | LangSmith (tracing) + Custom Log (`usage_events`) |
| Export | python-docx |
| Testing | pytest + ruff |

---

## 📄 License

MIT — sử dụng tự do cho mục đích giáo dục.
