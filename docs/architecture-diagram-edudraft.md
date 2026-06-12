# EduDraft AI — Architecture Diagram

Ba sơ đồ: **(1) Components**, **(2) Agent flow (LangGraph)**, **(3) Data flow (sequence)**.
Render được trên GitHub / VS Code (Mermaid). Bản nhúng trình duyệt: `docs/bao-cao-edudraft.html`.

---

## 1. Component diagram

```mermaid
graph TB
  subgraph FE["Frontend — React + Vite (:5173)"]
    Pages["Pages: Login / Dashboard / Lesson Form / Editor"]
    AuthCtx["auth.jsx — token context"]
    ApiC["api.js — REST client"]
  end

  subgraph BE["Backend — FastAPI (:8000)"]
    Routes["Routes: auth + lesson (12 endpoints)"]
    Deps["Deps: get_db / get_current_user"]
    subgraph SVC["Services"]
      Gen["generator — 3 nhóm call"]
      Retr["retrieval — RAG-lite keyword"]
      Chk["checklist — rule-based 13 tiêu chí"]
      Docx["export_docx + chem (subscript)"]
      LLMc["llm — client OpenAI-compatible"]
      Sec["security — hash + token"]
    end
  end

  subgraph AG["AI Agent — LangGraph"]
    Graph["generator_graph — nodes + nhánh + loop"]
  end

  subgraph DB["PostgreSQL — SQLAlchemy ORM"]
    Users[(users)]
    Projects[(lesson_projects)]
    Docs[(documents)]
    Drafts[(drafts)]
  end

  LLM["OpenAI-compatible LLM<br/>(+ mock fallback per-call)"]

  Pages --> ApiC
  AuthCtx --> ApiC
  ApiC -->|"REST /api/v1 + Bearer token"| Routes

  Routes --> Deps
  Routes --> Graph
  Routes --> Chk
  Routes --> Docx
  Deps --> Sec

  Graph --> Retr
  Graph --> Gen
  Graph --> Chk
  Gen --> LLMc
  LLMc -.->|"khi có key thật"| LLM

  Deps --> Users
  Routes --> Projects
  Routes --> Docs
  Retr --> Docs
  Routes --> Drafts
  Graph --> Drafts
```

**Đọc sơ đồ:** Frontend chỉ nói chuyện với Backend qua REST + Bearer token. Backend là nơi
duy nhất chạm DB và gọi Agent. LangGraph điều phối các services AI; chỉ `llm` gọi ra ngoài
(LLM), nếu không có key/ lỗi thì rơi về mock fallback.

---

## 2. Agent flow (LangGraph)

```mermaid
graph TD
  START([Lesson context + documents]) --> V[validate & normalize]
  V --> R{Có source doc?}
  R -->|Có| RET[retrieve chunks - keyword]
  R -->|Không| C1[core - Call 1]
  RET --> C1
  C1 --> SAFE{Thí nghiệm và thiếu safety?}
  SAFE -->|Thiếu| C1
  SAFE -->|OK| C2[học liệu - Call 2]
  C2 --> C3[quiz + answer key - Call 3]
  C3 --> M[merge JSON]
  M --> CHK[run checklist rule-based]
  CHK --> D{Còn fail sửa được và chưa quá 2 lượt?}
  D -->|Có| REGEN[regenerate đúng nhóm thiếu]
  REGEN --> M
  D -->|Hết lượt hoặc pass| SAVE[(save draft)]
  SAVE --> OUT([draft + checklist + evidence])
```

Mỗi nhóm call có nhánh lỗi riêng: parse JSON fail → retry 1 lần → mock fallback + đánh dấu `warn`.

---

## 3. Data flow — luồng generate → export (sequence)

```mermaid
sequenceDiagram
  actor T as Giáo viên
  participant FE as Frontend (React)
  participant API as FastAPI (lesson_routes)
  participant G as LangGraph generator
  participant R as retrieval
  participant L as LLM (+ mock)
  participant DB as PostgreSQL

  T->>FE: Nhập bài học + (tùy chọn) tài liệu
  FE->>API: POST /projects  (Bearer token)
  API->>DB: INSERT lesson_project
  FE->>API: POST /projects/{id}/documents
  API->>DB: INSERT document

  T->>FE: Bấm "Sinh nháp"
  FE->>API: POST /projects/{id}/generate
  API->>G: run_generator(context, documents)
  G->>R: chunk + keyword retrieve
  R-->>G: top-k source chunks
  loop 3 nhóm: core / học liệu / quiz
    G->>L: prompt ép JSON
    alt LLM ok
      L-->>G: JSON
    else thiếu key / lỗi
      L-->>G: mock fallback (warn)
    end
  end
  G->>G: merge + checklist (loop regenerate ≤ 2)
  G-->>API: draft + checklist + sources
  API->>DB: UPSERT draft
  API-->>FE: GenerateResponse
  FE-->>T: Editor + Quality checklist

  T->>FE: Sửa nội dung, bấm Export
  FE->>API: GET /projects/{id}/export.docx
  API->>DB: load draft
  API-->>FE: file DOCX (python-docx, subscript)
  FE-->>T: Tải file .docx
```
