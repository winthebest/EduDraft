# Architecture Diagram — EduDraft AI

## System Overview

```mermaid
graph TB
    User([Giáo viên Hóa 10])
    FE["Frontend — React + Vite<br/>(Login · Dashboard · LessonForm · Editor · Admin)"]

    User --> FE

    subgraph Backend["FastAPI Backend (src/main.py)"]
        AuthAPI["/api/v1/auth/*"]
        ProjAPI["/api/v1/projects/* — generate · generate-skeleton<br/>flow · export.docx · export-bundle.zip"]
        DocAPI["/api/v1/documents/extract-pdf"]
        SlideAPI["/api/v1/projects/{id}/slide-plan"]
        GroupAPI["/api/v1/groups (tổ chuyên môn)"]
        AdminAPI["/api/v1/admin/* (users · AI usage/errors)"]
    end

    FE -->|REST, cookie/JWT| AuthAPI
    FE --> ProjAPI
    FE --> DocAPI
    FE --> SlideAPI
    FE --> GroupAPI
    FE --> AdminAPI

    subgraph Agent["Agent layer — LangGraph (src/agents/)"]
        Graph["graph.py — StateGraph<br/>validate·retrieve·core·extras·merge·checklist·regen"]
        Nodes["nodes/lesson_nodes.py"]
    end

    subgraph Services["Services layer (src/services/)"]
        Gen["generator.py (3 nhóm call)"]
        Retr["retrieval.py / citations.py"]
        Ingest["ingest.py (OCR) · content_check.py"]
        Eval["checklist.py · evaluator.py · chem.py"]
        Slides["slides.py"]
        Export["export_docx.py"]
        LLM["llm.py (call_json retry/backoff/mock)"]
        Infra["usage · quota · rate_limit · guardrails · login_throttle"]
    end

    subgraph RAG["RAG layer (src/rag/)"]
        Chunk["chunking.py"]
        Embed["embeddings.py"]
        Retriever["retriever.py (bucket 5512)"]
        VStore["vector_store.py (Chroma/pg)"]
    end

    ProjAPI --> Graph
    Graph --> Nodes --> Gen
    Nodes --> Retr
    ProjAPI --> Eval
    ProjAPI --> Export
    DocAPI --> Ingest
    SlideAPI --> Slides
    Gen --> LLM
    Eval --> LLM
    Retr --> Retriever
    Retriever --> Embed
    Retriever --> VStore
    Ingest -->|text sạch| Retriever
    AuthAPI --> Infra
    AdminAPI --> Infra

    LLMProvider[("Qwen / DashScope<br/>LLM + embedding (OpenAI-compat)")]
    Voyage[("Voyage AI<br/>embedding (tùy chọn)")]
    Azure[("Azure Document Intelligence<br/>OCR (tùy chọn)")]
    Chroma[("ChromaDB<br/>vector store đĩa (dev/free)")]
    PG[("Postgres + pgvector<br/>(prod) · SQLite (test)")]

    LLM --> LLMProvider
    Embed --> LLMProvider
    Embed -.-> Voyage
    Ingest -.-> Azure
    Ingest --> LLMProvider
    VStore --> Chroma
    VStore -.-> PG
    Infra --> PG
```

## Data Flow — Sinh một giáo án (`POST /api/v1/projects/{id}/generate`)

```mermaid
sequenceDiagram
    participant FE as Frontend
    participant API as projects (threadpool)
    participant G as LangGraph generator
    participant RAG as RAG (retriever)
    participant LLM as Qwen/DashScope
    participant CL as Checklist (rule-based)

    FE->>API: POST /generate (context, documents?)
    API->>G: run graph (GenState)
    G->>G: ① validate context
    alt có tài liệu nguồn
        G->>RAG: ② retrieve theo 4 bucket 5512
        RAG->>LLM: embed 4 query (1 call) → query Chroma
        RAG-->>G: source_chunks (dedup, khóa project_id)
    end
    G->>LLM: ③ Call 1 core (objectives·procedure·safety·equations)
    LLM-->>G: core (lỗi → mock_core)
    alt bài thí nghiệm thiếu safety
        G->>G: ④ safety_gate → loop core (cap max_core_regenerate)
    end
    par song song
        G->>LLM: ⑤ Call 2 học liệu (student+teacher view)
    and
        G->>LLM: ⑤ Call 3 quiz + answer_key
    end
    G->>G: ⑥ merge core+materials+quiz → draft
    G->>CL: ⑦ run_checklist (13 tiêu chí) + cân bằng PTHH
    alt còn fail sửa được & regen_count < max
        G->>LLM: ⑧ regen đúng nhóm thiếu → merge lại
    end
    G-->>API: draft + checklist + source_chunks + warnings + used_mock
    API-->>FE: JSON (Editor + QualityPanel)
    FE->>API: (tùy) export.docx / export-bundle.zip
```

## Generator Sub-graph (LangGraph)

```mermaid
graph LR
    V((validate)) -->|có nguồn| R[retrieve]
    V -->|không nguồn| C[core]
    R --> C
    C -->|thiếu safety| C
    C -->|đủ safety| X[extras: học liệu ‖ quiz]
    X --> M[merge]
    M --> K[checklist]
    K -->|còn fail sửa được| RG[regen]
    RG --> M
    K -->|đạt / hết lượt| E((END))
```

## Component Details

| Component | Technology | Purpose |
|---|---|---|
| Frontend | React + Vite | Dashboard · LessonForm · Editor (sửa tại chỗ) · QualityPanel · Admin; client `api.js` (REST + thông báo lỗi thân thiện) |
| Backend | FastAPI (Python 3.11+) | REST API (`src/main.py`); tác vụ nặng chạy `run_in_threadpool` (Render 1 worker) |
| Agent | LangGraph `StateGraph` (`src/agents/`) | Pipeline sinh giáo án: nhánh (retrieve, safety) + loop (checklist regen) |
| Generator | `services/generator.py` | 3 nhóm call: core / học liệu / quiz — mỗi nhóm tự mock fallback |
| RAG | `src/rag/` | chunk 5512 → embed (DashScope v4) → Chroma/pg bucket retrieval + citation |
| PDF / OCR | `services/ingest.py`, `content_check.py` | trích PDF (text-layer / OCR vision·Azure, phát hiện garble) + kiểm nội dung |
| Đánh giá | `services/checklist.py`, `evaluator.py`, `chem.py` | checklist 13 tiêu chí + LLM judge + review_flags + cân bằng PTHH |
| LLM client | `services/llm.py` | `call_json` ép JSON + retry/backoff 429/503; mock khi không key |
| Provider | **Qwen / DashScope** (OpenAI-compatible) | LLM (qwen-max/plus/flash, vision) + embedding text-embedding-v4 (chung key) |
| Vector Store | ChromaDB (đĩa) / pgvector | embedding nguồn, khóa `project_id`; collection versioned theo provider·model·dim |
| Database / Auth | Postgres + pgvector (SQLite test) | users · projects · documents · usage_events · groups · admin_audit_logs |
| Observability | `usage.py` + middleware + LangSmith | latency · token · cost (giá Qwen thật) · lỗi mỗi call LLM |
| Deployment | Render (backend) · Vercel (frontend) · Docker + GitHub Actions | CI: ruff → pytest; keep-alive self-ping chống cold-start |

## Flow từng bước (streaming, human-in-the-loop)

Ngoài `POST /generate` một-lần, sản phẩm dùng flow từng nấc để giáo viên duyệt giữa chừng:

1. `POST /api/v1/projects/{id}/generate-skeleton` — sinh **khung** (tổng quan, mục tiêu, thiết bị, tiến trình a/b/c). Khung hiện ngay (shimmer nấc 1).
2. `POST /api/v1/projects/{id}/propose-materials` — AI đề xuất loại học liệu theo từng hoạt động.
3. `PUT /api/v1/projects/{id}/selections` — giáo viên chọn/cấu hình học liệu.
4. `POST /api/v1/projects/{id}/generate-materials` — sinh nội dung học liệu đã chọn.
5. `POST /api/v1/projects/{id}/sync` — đồng bộ học liệu vào giáo án (sửa tại chỗ, re-sync thông minh).
6. `/evaluate` · `/precheck` — kiểm chất lượng, rồi export DOCX/bundle.

## Deployment Architecture

```mermaid
graph LR
    subgraph Prod["Production"]
        VER["Vercel — frontend build (static)"]
        REN["Render — backend (Docker, uvicorn)"]
        DB[("Postgres + pgvector")]
        VER -->|VITE_API_URL / proxy /api/*| REN --> DB
    end
    subgraph Local["Local (docker-compose)"]
        BE["backend — uvicorn"]
        DBC[("postgres :5432 (pgvector)")]
        BE --> DBC
    end
```

- `Dockerfile` (multi-stage) build backend; `docker-compose.yml` chạy backend + Postgres.
- Frontend build tĩnh (`npm run build` → `frontend/dist`), deploy Vercel, trỏ `VITE_API_URL` về backend.
- Keep-alive self-ping + GitHub Actions chống cold-start (Render free ngủ sau idle).

## Security

- API keys chỉ ở `.env` (không commit) — `.env.example` chỉ chứa placeholder.
- Input validation qua Pydantic + prompt-injection detection ở biên API (`guardrails.py`).
- Xác thực JWT trong HttpOnly cookie; mọi route lesson kiểm `owner_id` cô lập dữ liệu (IDOR-safe trả 404).
- RBAC `user` / `admin` / `admin_viewer` (admin phụ chỉ xem, chặn mọi route ghi); audit log thao tác quản trị.
- CORS giới hạn theo `CORS_ORIGINS`; login throttle theo IP.
- ⚠️ *Giới hạn MVP:* chưa có refresh token/revocation server-side; production cần `JWT_SECRET_KEY` mạnh + `AUTH_COOKIE_SECURE=true`.

## Design Decisions

| Quyết định | Lựa chọn | Lý do |
|---|---|---|
| Backend framework | FastAPI | Async, auto-docs (Swagger), type-safe qua Pydantic |
| Agent | LangGraph | Cần nhánh có điều kiện (retrieval, safety) + vòng lặp regenerate — vượt một chain tuyến tính |
| Chia nhiều LLM call | core / học liệu / quiz | Prompt gọn, dễ regenerate đúng phần thiếu, giảm lỗi JSON dài |
| Checklist | rule-based | Tất định, giải thích được, làm tín hiệu cho vòng lặp regenerate |
| LLM provider | Qwen / DashScope (OpenAI-compat) | Free tier đủ demo multi-user; mock fallback khi không key |
| Embedding | DashScope `text-embedding-v4` (Voyage tùy chọn) | Dùng chung key/base_url với LLM, không cần key riêng; image prod nhẹ (không torch) |
| Vector store | Chroma (đĩa, dev/free) / pgvector (prod) | Tách `src.rag` sau adapter → dễ đổi backend; collection versioned theo provider·model·dim |
| Database | Postgres + pgvector (SQLite test) | Vector sống cùng DB; SQLite zero-config cho test |
| Frontend | React + Vite | Dev nhanh, proxy sẵn, build tĩnh dễ deploy |

---

## Xem thêm

- Deep-dive: [E2E Generation Pipeline](generation-pipeline-architecture.md) · [Document → RAG Blueprint](document-rag-blueprint.md)
- Plan/Spec từng feature: [`docs/plan/`](../plan/README.md)
- API chi tiết: [`reference/API.md`](../reference/API.md) · RAG: [`reference/RAG.md`](../reference/RAG.md)
- Nguồn sơ đồ `.mmd`: [`diagrams/`](../diagrams/)
