# Architecture — EduDraft AI

## System Overview

EduDraft AI là một ứng dụng 3 tầng: **React/Vite frontend** ↔ **FastAPI backend** ↔ **Postgres + pgvector** (SQLite cho test/fallback). Lõi sinh nội dung là một **agent LangGraph** điều phối nhiều lần gọi LLM (chia theo nhóm core / học liệu / quiz), kèm **nhánh có điều kiện** (retrieval, safety gate) và **vòng lặp regenerate** dựa trên một checklist chất lượng rule-based. App được thiết kế để chạy được cả khi **không có API key** nhờ cơ chế mock fallback.

## Architecture Diagram — Components

```mermaid
graph TB
    subgraph FE["Frontend — React + Vite"]
        UI["Pages: Login · Dashboard · LessonForm · Editor<br/>Components: Shell · Checklist · Icon"]
        APIJS["api.js — REST client<br/>(HttpOnly cookie, auto-logout 401)"]
        UI --> APIJS
    end

    subgraph BE["Backend — FastAPI  (prefix /api/v1)"]
        direction TB
        ROUTES["routes.py — gộp router + GET /status"]
        AUTH["auth_routes<br/>register · login · logout"]
        LESSON["lesson_routes<br/>projects CRUD · documents · classify<br/>generate · draft · checklist · export.docx"]
        DOC["document_routes<br/>POST /documents/extract-pdf"]
        TPL["template_routes<br/>GET /templates (CV 5512)"]
        DEPS["deps — JWT cookie/Bearer fallback + DB session"]

        subgraph SVC["services"]
            GEN["generator — LLM theo nhóm + mock"]
            CLS["classify — FR-18 loại bài"]
            ING["ingest — pypdf + vision OCR"]
            CHK["checklist — 13 tiêu chí"]
            DOCX["export_docx · chem"]
            TPLS["templates"]
            LLMSVC["llm — call_json / call_vision"]
            SEC["security — hash + JWT"]
            RET["retrieval (adapter)"]
        end

        AGENT["LangGraph generator<br/>(graph.py · nodes · state)"]

        subgraph RAG["src/rag — RAG semantic"]
            CHUNK["chunking"] --> EMB["embeddings<br/>Voyage (voyage-4)"]
            EMB --> VS["vector_store — pgvector"]
            VS --> RETR["retriever — top-k"]
        end
    end

    subgraph DATA["Data Layer — SQLAlchemy 2.0"]
        DB[("Postgres + pgvector<br/>users · lesson_projects<br/>documents · drafts · usage_events")]
    end

    LLM["Qwen — OpenAI-compatible<br/>(chat + vision)"]
    PGV[("pgvector store<br/>(trong Postgres)")]

    APIJS -->|"HTTP/REST + cookie"| ROUTES
    ROUTES --> AUTH & LESSON & DOC & TPL
    AUTH --> SEC
    AUTH & LESSON & DOC & TPL --> DEPS
    LESSON --> AGENT
    LESSON --> CLS & CHK & DOCX
    DOC --> ING
    TPL --> TPLS
    AGENT --> GEN & CHK & RET
    RET --> RETR
    GEN --> LLMSVC
    CLS --> LLMSVC
    ING --> LLMSVC
    LLMSVC -->|"gọi LLM, lỗi → mock fallback"| LLM
    VS --> PGV
    DEPS --> DB
    LESSON --> DB
    AUTH --> DB
```

> Nguồn `.mmd`: [`docs/diagrams/01-components.mmd`](docs/diagrams/01-components.mmd)

## Components

### 1. Frontend (React + Vite)
- **Mục đích:** giao diện cho giáo viên — đăng nhập, tạo/sửa project bài học, chạy sinh nháp, sửa từng module, export DOCX.
- **Pages:** `Dashboard` (danh sách project), `LessonForm` (nhập bối cảnh), `Editor` (xem/sửa draft + checklist).
- **State:** user giữ trong React state; JWT nằm trong HttpOnly cookie do backend set. 401 → dọn dữ liệu auth cũ và chuyển về `/login`.
- **Dev:** Vite proxy `/api` và `/health` → backend `:8000`. Prod: đặt `VITE_API_URL`.

### 2. Backend (FastAPI)
- **API Design:** RESTful, mọi route dưới prefix `/api/v1` (xem [`docs/reference/API.md`](docs/reference/API.md)).
- **Auth:** `POST /auth/login` verify password rồi set JWT vào HttpOnly cookie; `GET /auth/me` khôi phục user; `POST /auth/logout` xóa cookie. `src/api/deps.py` đọc cookie và vẫn giữ Bearer fallback cho API client thủ công.
- **CORS:** cấu hình từ `CORS_ORIGINS`.
- **Lifespan:** khi khởi động gọi `init_db()` để tạo bảng + seed tài khoản demo.
- **Validation:** toàn bộ I/O qua Pydantic schemas (`src/models/schemas.py`).

### 3. AI Agent (LangGraph)
- **Loại:** custom generator graph (không phải ReAct) — pipeline có nhánh + loop, định nghĩa ở `src/agents/graph.py`.
- **State:** `GenState` (TypedDict, `total=False`) — `src/agents/state.py`. Mỗi node đọc/ghi phần của mình: `context`, `documents`, `sources`, `core`, `materials`, `quiz`, `draft`, `checklist`, cùng các biến điều khiển `core_attempts`, `regen_count`, `used_mock`, `warnings`.
- **Nodes** (`src/agents/nodes/lesson_nodes.py`):
  - `validate` — normalize context (đảm bảo list/dict mặc định).
  - `retrieve` — RAG semantic: chunk tài liệu + embed (Voyage) + semantic search top-k qua pgvector (chỉ chạy khi có document; xem [`docs/reference/RAG.md`](docs/reference/RAG.md)).
  - `core` — sinh phần lõi giáo án (overview, objectives, procedure, safety…).
  - `extras` — sinh học liệu (slide_outline, homework) + quiz + answer key trong **1 call gộp** (giảm rate-limit); tách lại thành materials/quiz khi merge.
  - `merge` — gộp core + materials + quiz thành 1 draft.
  - `checklist` — chấm 13 tiêu chí rule-based.
  - `regen` — regenerate đúng nhóm module còn fail sửa được.
- **Nhánh & loop:**
  - *Nhánh retrieval:* có document → `retrieve`, không thì thẳng tới `core`.
  - *Safety gate:* bài có thí nghiệm/hóa chất mà thiếu `safety_notes` → quay lại `core` (tối đa 2 lần qua `core_attempts`).
  - *Vòng lặp checklist:* còn `fail` sửa được và `regen_count < MAX_REGENERATE` → `regen` → `merge` lại; ngược lại kết thúc.
- **Mock fallback:** khi không có API key thật hoặc gọi LLM lỗi, mỗi nhóm sinh dữ liệu mock và đánh dấu `used_mock=True` + thêm warning.

```mermaid
graph LR
    START([entry]) --> V[validate]
    V -->|có document| R[retrieve]
    V -->|không| C[core]
    R --> C
    C -->|thiếu safety & cần thí nghiệm| C
    C -->|ok| X["extras: học liệu + quiz (1 call)"]
    X --> MG[merge]
    MG --> CK[checklist]
    CK -->|còn fail sửa được & chưa hết lượt| RG[regen]
    RG --> MG
    CK -->|đạt / hết lượt| E([END])
```

> Nguồn `.mmd`: [`docs/diagrams/03-agent-graph.mmd`](docs/diagrams/03-agent-graph.mmd)

### 4. Database
- **Type:** Postgres + pgvector (dev qua `docker compose up -d db`, production Supabase) đặt qua `DATABASE_URL`. SQLite chỉ là fallback zero-config + DB cho test.
- **ORM:** SQLAlchemy 2.0 (`src/models/db_models.py`), tạo bảng tự động lúc khởi động (chưa dùng Alembic ở MVP).
- **Tables:**
  - `users` — tài khoản (email, password_hash; `demo_token` là cột legacy không còn dùng trong flow hiện tại).
  - `lesson_projects` — bối cảnh bài học + `status` (draft/reviewed/exported).
  - `documents` — tài liệu nguồn cho RAG (1 project : N document).
  - `drafts` — kết quả sinh (1 project : 1 draft): `content_json`, `checklist_json`, `source_chunks_json`.

### 5. Retrieval (RAG semantic)
- Implementation thật ở **`src/rag/`** (chunking → embeddings → vector store → retriever); `src/services/retrieval.py` chỉ là **adapter mỏng** giữ shape dict cũ để graph/API không phụ thuộc vào backend retrieval.
- Tài liệu được chunk theo heading Markdown, embed bằng **Voyage AI** (`voyage-4`, 1024 chiều — API, không cần torch nên image prod nhẹ), upsert vào **pgvector** (bảng `rag_chunks` trong Postgres) với `stable_chunk_id` để upsert đè không tạo bản trùng, rồi **semantic search top-k** lọc theo scope của lần generate hiện tại.
- Vector backend chọn qua `VECTOR_BACKEND`: **`pgvector`** (mặc định dev/prod — sống qua restart, khớp deploy) hoặc **`chroma`** (đĩa local, tùy chọn thử nhanh). Chi tiết: [`docs/reference/RAG.md`](docs/reference/RAG.md).

## Data Flow

### Sơ đồ tổng — vòng đời một giáo án

```mermaid
sequenceDiagram
    actor T as Giáo viên
    participant FE as Frontend (api.js)
    participant API as FastAPI /api/v1
    participant ING as ingest (pypdf/OCR)
    participant G as LangGraph generator
    participant RAG as src/rag (Voyage + pgvector)
    participant LLM as LLM Qwen (chat/vision)
    participant DB as DB (SQLAlchemy)

    T->>FE: Đăng nhập
    FE->>API: POST /auth/login
    API->>DB: verify password
    API-->>FE: Set-Cookie HttpOnly + user

    Note over T,DB: (Tùy chọn) nạp tài liệu nguồn — RAG
    T->>FE: Upload PDF
    FE->>API: POST /documents/extract-pdf
    API->>ING: extract_pdf_smart()
    ING->>LLM: vision OCR (nếu PDF scan)
    ING-->>FE: text + cờ low_confidence
    T->>FE: Rà text → lưu nguồn
    FE->>API: POST /projects/{id}/documents
    API->>DB: insert documents

    Note over T,DB: Sinh nháp
    T->>FE: (tùy chọn) Đề xuất loại bài
    FE->>API: POST /projects/{id}/classify
    API->>LLM: classify_lesson_type (fallback heuristic)
    API-->>FE: lesson_type đề xuất

    T->>FE: Tạo & sinh nháp
    FE->>API: POST /projects/{id}/generate
    API->>G: run_generator(context, documents)
    G->>RAG: retrieve top-k (nếu có document)
    RAG->>RAG: embed query (Voyage) → pgvector top-k
    RAG-->>G: source chunks
    G->>LLM: core → extras (học liệu + quiz, gộp 1 call; mock nếu lỗi)
    G->>G: merge → checklist → regen loop
    G-->>API: draft + checklist + sources + warnings
    API->>DB: upsert drafts
    API-->>FE: GenerateResponse

    Note over T,DB: Rà soát & xuất bản
    T->>FE: Sửa module
    FE->>API: PUT /projects/{id}/draft (recompute_checklist)
    API->>DB: upsert drafts
    T->>FE: Export
    FE->>API: GET /projects/{id}/export.docx
    API->>DB: status = exported
    API-->>FE: file .docx
```

> Nguồn `.mmd`: [`docs/diagrams/02-dataflow.mmd`](docs/diagrams/02-dataflow.mmd)

### Chi tiết — sinh một giáo án (`/generate`)

1. Frontend gọi `POST /api/v1/projects/{id}/generate` (kèm cookie đăng nhập).
2. `lesson_routes.generate` xác thực chủ sở hữu (`owner_id`), gom documents, dựng `context` qua `_build_context`.
3. Gọi `run_generator(context, documents)` → chạy LangGraph: validate → (retrieve) → core → (safety loop) → materials → quiz → merge → checklist → (regen loop).
4. Kết quả (`draft`, `checklist`, `source_chunks`, `warnings`, `used_mock`) được **upsert vào bảng `drafts`**; nếu project đang `exported` thì hạ về `draft`.
5. Trả `GenerateResponse` (kèm `elapsed_seconds`) về frontend; Editor hiển thị draft + checklist.
6. Giáo viên sửa → `PUT .../draft` (tùy chọn tính lại checklist) → `GET .../export.docx` để tải Word (đặt `status = exported`).

## Deployment Architecture

```mermaid
graph LR
    subgraph Prod["Production"]
        VER["Vercel — frontend build (static)"]
        REN["Render — backend (Docker, uvicorn)"]
        SUP[("Supabase — Postgres + pgvector")]
        VER -->|proxy /api/*| REN --> SUP
    end
    subgraph Local["Local (docker-compose)"]
        BE["backend - uvicorn"]
        DBC[("postgres :5432 (pgvector)")]
        BE --> DBC
    end
```

> Nguồn `.mmd`: [`docs/diagrams/04-deployment.mmd`](docs/diagrams/04-deployment.mmd)

- `Dockerfile` (multi-stage) build backend; `docker-compose.yml` chạy backend + Postgres.
- Frontend build tĩnh (`npm run build` → `frontend/dist`), deploy riêng (vd Vercel) và trỏ `VITE_API_URL` về backend.

## Security

- API keys chỉ ở `.env` (không commit) — `.env.example` chỉ chứa placeholder.
- Input validation qua Pydantic.
- Xác thực bằng JWT trong HttpOnly cookie; mọi route lesson kiểm tra `owner_id` để cô lập dữ liệu giữa người dùng.
- CORS giới hạn theo `CORS_ORIGINS`.
- ⚠️ *Giới hạn MVP:* chưa có refresh token/revocation server-side; production cần `JWT_SECRET_KEY` mạnh và `AUTH_COOKIE_SECURE=true`.

## Design Decisions

| Quyết định | Lựa chọn | Lý do |
|------------|----------|-------|
| Backend framework | FastAPI | Async, auto-docs (Swagger), type-safe qua Pydantic |
| Agent | LangGraph | Cần nhánh có điều kiện (retrieval, safety) + vòng lặp regenerate — vượt khả năng một chain tuyến tính |
| Chia nhiều LLM call | core / materials / quiz | Mỗi nhóm prompt gọn, dễ regenerate đúng phần thiếu, giảm lỗi JSON dài |
| Checklist | rule-based | Kết quả tất định, giải thích được, làm tín hiệu cho vòng lặp regenerate |
| Database | Postgres + pgvector | Vector store sống cùng DB (1 hạ tầng); SQLite cho test/zero-config |
| Retrieval | Voyage embeddings + pgvector | Embed qua API (image prod nhẹ, không torch); tách `src.rag` sau adapter để dễ đổi vector DB (Chroma vẫn là tùy chọn) |
| Frontend | React + Vite | Dev nhanh, proxy sẵn, build tĩnh dễ deploy |
