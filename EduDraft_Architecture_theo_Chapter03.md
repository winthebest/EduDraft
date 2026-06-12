# EduDraft AI — Architecture Document (theo hướng chapter-03)

Tài liệu này áp dụng các chuẩn của chapter-03 (kiến trúc 3 tầng, state machine có nhánh/loop, Mermaid diagram, ADR) **vào sản phẩm workflow EduDraft AI**, không biến nó thành chatbot. Mục tiêu: vừa khớp tiêu chí chấm của chương, vừa giữ nguyên quyết định "workflow product, không chatbot".

---

## 1. Đóng khung theo kiến trúc 3 tầng

| Tầng | Trong EduDraft | Trách nhiệm |
|---|---|---|
| Frontend | HTML/JS tĩnh hoặc React nhẹ (login, dashboard, lesson form, editor, export) | Hiển thị, nhập liệu, gọi 12 REST endpoint. Không chứa business logic. |
| Backend | FastAPI | Auth demo, CRUD project/document/draft, gọi Agent, chạy checklist rule-based, export DOCX. Là nơi validate input và kiểm soát luồng. |
| AI Agent | LangGraph generator | Nhận lesson context + source chunks, sinh draft theo schema, tự sửa qua loop checklist. Không giao tiếp trực tiếp với frontend. |

Điểm khác biệt so với ví dụ trong chapter-03: EduDraft **không có chat interface streaming**. Thay vào đó frontend gọi `POST /generate` một lần và nhận draft đầy đủ. Đây là quyết định sản phẩm có chủ đích, được giải trình ở ADR-001. Để bù phần UX "màn hình trống" mà chương cảnh báo, backend có thể stream tiến độ theo từng nhóm module (core → học liệu → quiz) vì generator vốn đã tách 3 call.

---

## 2. Agent flow đã chỉnh — để LangGraph thực sự cần thiết

Vấn đề ở bản V2: luồng generator là tuyến tính (Call 1 → 2 → 3 → checklist), tức một *chain* chứ không cần *state machine*. Theo đúng luận điểm chapter-03, LangGraph chỉ xứng đáng khi có **rẽ nhánh + vòng lặp**. Bản dưới thêm ba điểm đó:

- **Nhánh có điều kiện ở retrieval:** chỉ chạy node retrieval nếu project có source document; không có thì bỏ qua.
- **Nhánh an toàn:** nếu bài có thí nghiệm nhưng `safety_notes` rỗng → ép quay lại regenerate core.
- **Vòng lặp checklist:** sau khi chạy checklist rule-based, nếu có item `fail` thuộc nhóm module sửa được **và** số lần regenerate chưa vượt ngưỡng (ví dụ 2) → quay lại regenerate đúng nhóm module thiếu; nếu hết ngưỡng → đánh dấu `warn` và đi tiếp. Đây chính là agentic loop, thay cho conversational loop của chatbot.

Per-call retry JSON (tối đa 1 lần) → mock fallback + `warn` vẫn giữ nguyên. Retry + loop checklist cộng lại là phần biện minh chính cho việc dùng LangGraph thay vì chain.

### Sơ đồ Agent Flow

```mermaid
graph TD
    START([Lesson context + sources]) --> V[Validate & normalize]
    V --> R{Có source doc?}
    R -->|Có| RET[Retrieve chunks - keyword]
    R -->|Không| C1[Gen Core - Call 1]
    RET --> C1
    C1 --> SAFE{Có thí nghiệm và thiếu safety?}
    SAFE -->|Thiếu| C1
    SAFE -->|OK| C2[Gen Học liệu - Call 2]
    C2 --> C3[Gen Quiz + Answer key - Call 3]
    C3 --> M[Merge & validate JSON]
    M --> CHK[Run checklist rule-based]
    CHK --> D{Có fail sửa được và còn lượt regenerate?}
    D -->|Có| REGEN[Regenerate đúng nhóm module thiếu]
    REGEN --> M
    D -->|Hết lượt hoặc pass| SAVE[Save draft]
    SAVE --> OUT([Draft + checklist + evidence])
```

Mỗi call vẫn có nhánh lỗi riêng: parse JSON fail → retry 1 lần → mock fallback + đánh dấu `warn`.

---

## 3. System Overview Diagram

```mermaid
graph TB
    subgraph FE["Frontend (HTML/JS hoặc React nhẹ)"]
        Login[Login]
        Dash[Dashboard]
        Form[Lesson Form]
        Editor[Review & Editor]
        Exp[Export]
    end

    subgraph BE["Backend (FastAPI)"]
        Auth[Auth demo]
        ProjAPI[Projects API]
        Gen[Generate endpoint]
        ChkSvc[Checklist service]
        Docx[Export DOCX - python-docx]
    end

    subgraph AG["AI Agent (LangGraph)"]
        Retr[Retrieval keyword]
        GCore[Gen Core]
        GMat[Gen Học liệu]
        GQuiz[Gen Quiz + Answer key]
        Loop[Checklist loop]
    end

    subgraph DATA["Data (SQLite)"]
        Users[(users)]
        Projects[(lesson_projects)]
        Docs[(documents)]
        Drafts[(drafts)]
    end

    LLM[LLM API + mock fallback]

    Login --> Auth
    Dash --> ProjAPI
    Form --> ProjAPI
    Form --> Gen
    Editor --> ProjAPI
    Exp --> Docx
    Gen --> Retr
    Retr --> GCore
    GCore --> GMat --> GQuiz --> Loop
    Loop --> ChkSvc
    GCore --> LLM
    GMat --> LLM
    GQuiz --> LLM
    ProjAPI --> Projects
    Auth --> Users
    Form --> Docs
    Gen --> Drafts
```

Lưu ý: **không có vector DB** trong sơ đồ vì MVP dùng RAG-lite keyword (xem ADR-003). Đây là điểm khác với ví dụ ChromaDB trong chapter-03 và là chủ đích, không phải thiếu sót.

---

## 4. Architecture Decision Records

### ADR-001: Workflow product có kiểm soát thay vì chatbot

**Ngày:** 2026-06-12
**Trạng thái:** Accepted

**Bối cảnh.** Giáo viên Hóa cần bản nháp giáo án + học liệu có cấu trúc, sửa được và export DOCX, kèm kiểm soát chất lượng/an toàn. Ví dụ chuẩn của chapter-03 là chat interface streaming với agentic RAG loop.

**Các lựa chọn.**
1. Chatbot chat-streaming kiểu chapter-03 — quen thuộc, hợp tài liệu, nhưng output tự do khó kiểm soát cấu trúc và an toàn.
2. Workflow có bước cố định (form → generate → editor → checklist → export) — output theo schema, dễ kiểm tra, dễ export.

**Quyết định.** Chọn lựa chọn 2 (workflow product).

**Lý do.** Output cần cấu trúc theo module để render và sửa từng phần; checklist an toàn/đáp án cần một output xác định để kiểm tra; giảm bề mặt hallucination so với chat tự do; phù hợp deliverable DOCX.

**Hệ quả.** Không có chat streaming → cần UX tiến độ cho bước generate (≤90s). LangGraph không còn lý do "conversational loop", nên phải biện minh bằng checklist-regenerate loop (xem ADR-002). Mất tính linh hoạt hỏi-đáp tự do, chấp nhận được trong scope 2 tuần.

---

### ADR-002: LangGraph 3 call + checklist-regenerate loop thay vì 1 call hoặc chain tuyến tính

**Ngày:** 2026-06-12
**Trạng thái:** Accepted

**Bối cảnh.** Generator phải sinh ~13 module JSON. Chương trình yêu cầu dùng LangGraph. Nhưng chapter-03 nói rõ: nếu luồng chỉ tuyến tính thì một chain là đủ, LangGraph chỉ xứng đáng khi có nhánh/loop.

**Các lựa chọn.**
1. Một lần gọi LLM trả toàn bộ JSON — đơn giản nhưng JSON dài, dễ cắt cụt, retry tốn kém (làm lại tất cả).
2. Chain tuyến tính 3 call — JSON ngắn hơn nhưng vẫn không có nhánh/loop, không tận dụng LangGraph.
3. LangGraph state machine: 3 node generate + node retrieval có điều kiện + node checklist + vòng regenerate khi `fail`.

**Quyết định.** Chọn lựa chọn 3.

**Lý do.** JSON mỗi call ngắn → ổn định, retry per-call rẻ. Vòng checklist-fail → regenerate module thiếu vừa nâng chất lượng output vừa tạo agentic loop thật, nên LangGraph có lý do tồn tại đúng theo lập luận chapter-03. Nhánh retrieval-có-điều-kiện và nhánh safety-gate bổ sung tính state-machine.

**Hệ quả.** Nhiều code orchestration hơn. Latency do 3 call tuần tự + có thể lặp → phải giới hạn số lần regenerate (vd 2) để chặn thời gian, giữ target time-to-draft ≤90s. Call 2/3 nhận output Call 1 làm context.

---

### ADR-003: RAG-lite keyword cho MVP, hoãn embedding/vector DB

**Ngày:** 2026-06-12
**Trạng thái:** Accepted

**Bối cảnh.** Cần grounding từ tài liệu nguồn (SGK, mẫu giáo án) trong 2 tuần. chapter-03 giới thiệu vector DB (ChromaDB/pgvector) cho RAG nhưng cũng nêu nguyên tắc YAGNI: đừng over-engineer database layer, thêm khi thực sự cần.

**Các lựa chọn.**
1. Vector DB + embedding đầy đủ — chất lượng truy xuất tốt, nhưng tốn thời gian setup, rủi ro trễ Day 5-7.
2. RAG-lite: chunk theo heading/đoạn + keyword matching — đủ để demo grounding, gần như không tốn hạ tầng.

**Quyết định.** Chọn lựa chọn 2 cho MVP.

**Lý do.** Corpus nhỏ, mục tiêu chỉ là chứng minh grounding trong demo; theo YAGNI của chapter-03, embedding chưa cần thiết ở giai đoạn này; giữ buffer cho generator vốn là vùng rủi ro cao nhất.

**Hệ quả.** Chất lượng truy xuất thấp hơn semantic search. Đường nâng cấp rõ ràng: thay node retrieval bằng ChromaDB hoặc pgvector ở giai đoạn sau mà không đổi phần còn lại của graph. Cần đánh dấu giới hạn này trong report.

---

## 5. Checklist áp dụng (so với chuẩn chapter-03)

- [x] Đóng khung 3 tầng rõ ràng, mỗi tầng một trách nhiệm.
- [x] Agent có nhánh + loop thật (LangGraph được biện minh).
- [x] System Overview diagram (Mermaid).
- [x] Agent Flow diagram (Mermaid).
- [ ] Deployment diagram — tùy chọn cho MVP demo local; thêm nếu có Docker.
- [x] Tối thiểu 2-3 ADR theo template Context/Alternatives/Decision/Rationale/Consequences.
- [ ] Cân nhắc bổ sung: async cho 3 call LLM tuần tự; error handling phân biệt dev/prod (không lộ stack trace); stream tiến độ theo module cho bước generate.
