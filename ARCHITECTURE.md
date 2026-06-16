# Architecture — EduDraft AI

## System Overview

EduDraft AI là một ứng dụng 3 tầng: **React/Vite frontend** ↔ **FastAPI backend** ↔ **SQLite/Postgres**. Lõi sinh nội dung là một **agent LangGraph** điều phối nhiều lần gọi LLM (chia theo nhóm core / học liệu / quiz), kèm **nhánh có điều kiện** (retrieval, safety gate) và **vòng lặp regenerate** dựa trên một checklist chất lượng rule-based. App được thiết kế để chạy được cả khi **không có API key** nhờ cơ chế mock fallback.

## Architecture Diagram

```mermaid
graph TB
    subgraph FE[Frontend - React + Vite]
        UI[Dashboard / Editor / LessonForm]
    end

    subgraph BE[Backend - FastAPI /api/v1]
        AUTH[auth_routes<br/>login / logout]
        LESSON[lesson_routes<br/>projects · documents · generate · draft · checklist · export]
        DEPS[deps<br/>Bearer token + DB session]
        AGENT[LangGraph generator]
        SVC[services<br/>generator · retrieval · checklist · export_docx · chem]
    end

    subgraph DATA[Data Layer]
        DB[(SQLite / Postgres<br/>users · lesson_projects<br/>documents · drafts)]
    end

    LLM[OpenAI-compatible LLM]

    UI -->|HTTP/REST + Bearer| AUTH
    UI -->|HTTP/REST + Bearer| LESSON
    AUTH --> DEPS
    LESSON --> DEPS
    LESSON --> AGENT
    AGENT --> SVC
    SVC -->|gọi LLM, fallback mock| LLM
    DEPS --> DB
    LESSON --> DB
```

## Components

### 1. Frontend (React + Vite)
- **Mục đích:** giao diện cho giáo viên — đăng nhập, tạo/sửa project bài học, chạy sinh nháp, sửa từng module, export DOCX.
- **Pages:** `Dashboard` (danh sách project), `LessonForm` (nhập bối cảnh), `Editor` (xem/sửa draft + checklist).
- **State:** token + user lưu ở `localhost`; gọi API qua `frontend/src/api.js` (client REST mỏng). 401 → tự dọn phiên và chuyển về `/login`.
- **Dev:** Vite proxy `/api` và `/health` → backend `:8000`. Prod: đặt `VITE_API_URL`.

### 2. Backend (FastAPI)
- **API Design:** RESTful, mọi route dưới prefix `/api/v1` (xem [`docs/API.md`](docs/API.md)).
- **Auth:** token demo (không phải JWT). `POST /auth/login` trả `token`, lưu vào cột `users.demo_token`; các route khác yêu cầu header `Authorization: Bearer <token>` (xử lý ở `src/api/deps.py`).
- **CORS:** cấu hình từ `CORS_ORIGINS`.
- **Lifespan:** khi khởi động gọi `init_db()` để tạo bảng + seed tài khoản demo.
- **Validation:** toàn bộ I/O qua Pydantic schemas (`src/models/schemas.py`).

### 3. AI Agent (LangGraph)
- **Loại:** custom generator graph (không phải ReAct) — pipeline có nhánh + loop, định nghĩa ở `src/agents/graph.py`.
- **State:** `GenState` (TypedDict, `total=False`) — `src/agents/state.py`. Mỗi node đọc/ghi phần của mình: `context`, `documents`, `sources`, `core`, `materials`, `quiz`, `draft`, `checklist`, cùng các biến điều khiển `core_attempts`, `regen_count`, `used_mock`, `warnings`.
- **Nodes** (`src/agents/nodes/lesson_nodes.py`):
  - `validate` — normalize context (đảm bảo list/dict mặc định).
  - `retrieve` — RAG semantic: chunk tài liệu + embed + semantic search top-4 qua ChromaDB (chỉ chạy khi có document; xem [`docs/RAG.md`](docs/RAG.md)).
  - `core` — sinh phần lõi giáo án (overview, objectives, procedure, safety…).
  - `materials` — sinh học liệu (worksheet, homework, differentiation).
  - `quiz` — sinh quiz + answer key.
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
    C -->|ok| M[materials]
    M --> Q[quiz]
    Q --> MG[merge]
    MG --> CK[checklist]
    CK -->|còn fail sửa được & chưa hết lượt| RG[regen]
    RG --> MG
    CK -->|đạt / hết lượt| E([END])
```

### 4. Database
- **Type:** SQLite mặc định (`data/edudraft.db`), có thể chuyển Postgres qua `DATABASE_URL` (service `db` trong `docker-compose.yml`).
- **ORM:** SQLAlchemy 2.0 (`src/models/db_models.py`), tạo bảng tự động lúc khởi động (chưa dùng Alembic ở MVP).
- **Tables:**
  - `users` — tài khoản (email, password_hash, `demo_token`).
  - `lesson_projects` — bối cảnh bài học + `status` (draft/reviewed/exported).
  - `documents` — tài liệu nguồn cho RAG (1 project : N document).
  - `drafts` — kết quả sinh (1 project : 1 draft): `content_json`, `checklist_json`, `source_chunks_json`.

### 5. Retrieval (RAG semantic)
- Implementation thật ở **`src/rag/`** (chunking → embeddings → ChromaDB vector store → retriever); `src/services/retrieval.py` chỉ là **adapter mỏng** giữ shape dict cũ để graph/API không phụ thuộc vào backend retrieval.
- Tài liệu được chunk theo heading Markdown, embed bằng **SentenceTransformer** (đa ngữ, có tiếng Việt), upsert vào **ChromaDB** (`chroma_persist_dir`) với `stable_chunk_id` để upsert đè không tạo bản trùng, rồi **semantic search top-k** lọc theo scope của lần generate hiện tại.
- `chromadb` + `sentence-transformers` được **import lazy**: thiếu thư viện chỉ báo lỗi khi thực sự cần retrieval, không chặn app khởi động. Chi tiết: [`docs/RAG.md`](docs/RAG.md).

## Data Flow — sinh một giáo án

1. Frontend gọi `POST /api/v1/projects/{id}/generate` (kèm Bearer token).
2. `lesson_routes.generate` xác thực chủ sở hữu, gom documents, dựng `context`.
3. Gọi `run_generator(context, documents)` → chạy LangGraph: validate → (retrieve) → core → (safety loop) → materials → quiz → merge → checklist → (regen loop).
4. Kết quả (`draft`, `checklist`, `source_chunks`, `warnings`, `used_mock`) được **upsert vào bảng `drafts`**.
5. Trả `GenerateResponse` về frontend; Editor hiển thị draft + checklist.
6. Giáo viên sửa → `PUT .../draft` (tùy chọn tính lại checklist) → `GET .../export.docx` để tải Word.

## Deployment Architecture

```mermaid
graph LR
    subgraph Docker Compose
        BE[backend - uvicorn]
        DBC[(postgres :5432)]
    end
    FE[frontend build - static] --> BE --> DBC
```

- `Dockerfile` (multi-stage) build backend; `docker-compose.yml` chạy backend + Postgres.
- Frontend build tĩnh (`npm run build` → `frontend/dist`), deploy riêng (vd Vercel) và trỏ `VITE_API_URL` về backend.

## Security

- API keys chỉ ở `.env` (không commit) — `.env.example` chỉ chứa placeholder.
- Input validation qua Pydantic.
- Xác thực bằng Bearer token demo; mọi route lesson kiểm tra `owner_id` để cô lập dữ liệu giữa người dùng.
- CORS giới hạn theo `CORS_ORIGINS`.
- ⚠️ *Giới hạn MVP:* token demo không hết hạn và auth ở mức tối thiểu — không dùng cho production thật.

## Design Decisions

| Quyết định | Lựa chọn | Lý do |
|------------|----------|-------|
| Backend framework | FastAPI | Async, auto-docs (Swagger), type-safe qua Pydantic |
| Agent | LangGraph | Cần nhánh có điều kiện (retrieval, safety) + vòng lặp regenerate — vượt khả năng một chain tuyến tính |
| Chia nhiều LLM call | core / materials / quiz | Mỗi nhóm prompt gọn, dễ regenerate đúng phần thiếu, giảm lỗi JSON dài |
| Checklist | rule-based | Kết quả tất định, giải thích được, làm tín hiệu cho vòng lặp regenerate |
| Database | SQLite (dev) → Postgres | Khởi động không cần hạ tầng; nâng cấp Postgres khi deploy |
| Retrieval | ChromaDB + SentenceTransformers | Semantic search bám nội dung tốt hơn keyword; tách `src.rag` sau adapter để dễ đổi vector DB |
| Frontend | React + Vite | Dev nhanh, proxy sẵn, build tĩnh dễ deploy |
