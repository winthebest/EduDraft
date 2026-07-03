# Architecture Diagram — EduDraft AI

> 📌 Tài liệu kiến trúc đầy đủ (mô tả components, design decisions, security, deployment)
> được hợp nhất tại **[`../ARCHITECTURE.md`](../ARCHITECTURE.md)**. File này giữ ở đúng
> deliverable path `/docs/architecture_diagram.md` và tóm tắt các sơ đồ chính.
>
> Sơ đồ nhúng trực tiếp bằng **Mermaid** (render live trên GitHub/VS Code) — không dùng ảnh
> PNG tĩnh nữa. Nguồn `.mmd` vẫn nằm ở [`diagrams/`](diagrams/).

## 1. Components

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
            LLMSVC["llm — call_json / call_vision"]
            USG["usage — telemetry (token/cost/latency)"]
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
    LS["LangSmith (tracing)"]

    APIJS -->|"HTTP/REST + cookie"| ROUTES
    ROUTES --> AUTH & LESSON & DOC & TPL
    AUTH & LESSON & DOC & TPL --> DEPS
    LESSON --> AGENT
    LESSON --> CLS & CHK & DOCX
    DOC --> ING
    AGENT --> GEN & CHK & RET
    RET --> RETR
    GEN --> LLMSVC
    CLS --> LLMSVC
    ING --> LLMSVC
    LLMSVC -->|"gọi LLM, lỗi → mock fallback"| LLM
    LLMSVC --> USG & LS
    USG --> DB
    DEPS --> DB
    LESSON --> DB
    AUTH --> DB
```

## 2. Data Flow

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

    T->>FE: Tạo khung
    FE->>API: POST /projects/{id}/generate-skeleton
    API->>RAG: retrieve top-k (nếu có document)
    RAG-->>API: source chunks
    API->>LLM: skeleton
    API->>DB: upsert draft skeleton

    T->>FE: Duyệt khung + chọn học liệu
    FE->>API: POST /projects/{id}/propose-materials
    API->>LLM: đề xuất học liệu
    T->>FE: Chọn/cấu hình học liệu
    FE->>API: PUT /projects/{id}/selections

    T->>FE: Sinh học liệu + đồng bộ
    FE->>API: POST /projects/{id}/generate-materials
    API->>LLM: sinh từng học liệu đã chọn
    API-->>FE: GenerateMaterialsResponse
    FE->>API: POST /projects/{id}/sync
    API->>DB: upsert draft synced
    API->>DB: upsert drafts
    API-->>FE: SyncResponse

    Note over T,DB: Rà soát & xuất bản
    T->>FE: Sửa module
    FE->>API: PUT /projects/{id}/draft (recompute_checklist)
    API->>DB: upsert drafts
    T->>FE: Export
    FE->>API: GET /projects/{id}/export.docx
    API->>DB: status = exported
    API-->>FE: file .docx
```

## 3. Agent Graph (LangGraph)

```mermaid
graph LR
    START([entry]) --> V[validate]
    V -->|có document| R[retrieve]
    V -->|không| C[core]
    R --> C
    C -->|thiếu safety & cần thí nghiệm| C
    C -->|ok| X["extras: học liệu + quiz"]
    X --> MG[merge]
    MG --> CK[checklist]
    CK -->|còn fail sửa được & chưa hết lượt| RG[regen]
    RG --> MG
    CK -->|đạt / hết lượt| E([END])
```

## 4. Deployment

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

---

Chi tiết: [`../ARCHITECTURE.md`](../ARCHITECTURE.md) · API: [`reference/API.md`](reference/API.md) · RAG: [`reference/RAG.md`](reference/RAG.md)
