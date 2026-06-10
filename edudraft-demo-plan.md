# EduDraft AI — Kế hoạch demo MVP 3–4 ngày (PA0)

**Ngày lập:** 10/06/2026 · **Cập nhật:** 10/06/2026 — chuyển sang **Toán THPT**, đưa logic AI vào FastAPI trong `src/` · **Căn cứ:** PRD v1.1 (06/06/2026)

**Mục tiêu:** Có bản demo chạy được end-to-end với synthetic data trong 3–4 ngày, thiết kế sẵn đường tiến hoá lên kiến trúc PA2 (Supabase + AI worker Python) cho môn Toán THPT mà không phải viết lại.

---

## 1. Nguyên tắc cắt gọt

1. Chỉ build thật những gì tạo "wow" khi demo: generate có căn cứ, review panel với evidence (FR-06), export DOCX.
2. Mọi thứ khác giả lập bằng synthetic data seed sẵn — đặc biệt là phần upload/parse tài liệu (tốn cả ngày, không tạo wow).
3. Mọi quyết định kỹ thuật phải có đường nâng cấp rõ ràng (xem mục 10), tránh code vứt đi.
4. Demo ≠ MVP của PRD: tiêu chí nghiệm thu ở mục 7.3 PRD áp dụng cho pilot, không áp cho bản demo này.

## 2. Kiến trúc demo (PA0)

| Hạng mục | Lựa chọn | Lý do |
|---|---|---|
| Backend AI | FastAPI trong `src/` (template sẵn có): generate · quality check · export | Khớp CI (ruff + pytest) và tiêu chí Code Quality của BTC; trùng luôn đích PA2 — không phải migrate |
| Frontend | Next.js (App Router), chỉ làm UI gọi FastAPI | UI trông như sản phẩm thật khi demo cho stakeholder |
| Auth · DB · Storage | Supabase | FR-00 là P0; email/password + tài khoản seed sẵn; RLS chi tiết để sau |
| LLM | Claude API qua SDK `anthropic`, gọi từ FastAPI (thay `langchain-openai` trong requirements.txt, sửa env CI) | Quy mô demo không cần queue riêng |
| Retrieval | Context stuffing theo metadata — không vector DB | 3–5 tài liệu synthetic nhét vừa prompt; vẫn demo được grounding + evidence |
| Generation | Nhiều call ngắn theo từng module, UI load lần lượt từng khối — không token-streaming | Tránh 1 call 90 giây; cảm nhận nhanh (tinh thần NFR-03) mà code ngày 2 nhẹ hơn nhiều |
| Quality check | 1 call riêng trả JSON checklist + evidence | Tái hiện đúng bảng 5.4.2–5.4.3 của PRD |
| Export | Thư viện `python-docx`, template cố định | FR-08 ở mức demo; export nằm cùng backend FastAPI |
| Deploy | Backend Render/Railway + frontend Vercel | BTC yêu cầu Live URL (deliverable #5); né timeout serverless với call dài |

**Hai quyết định then chốt:**

1. **`retrieveContext()` là một hàm riêng ngay từ ngày 1.** Bản demo: chọn tài liệu theo metadata (lớp, unit) rồi trả nguyên văn. Bản thật: thay ruột bằng pgvector + rerank. Code gọi nó không thay đổi.
2. **Generate theo module rời:** mục tiêu → khởi động → hình thành kiến thức → luyện tập/vận dụng → worksheet → quiz → đáp án. Mỗi call dưới 30 giây, UI hiển thị dần từng khối qua trạng thái "đang sinh..." — không cần token-streaming.

## 3. Sơ đồ kiến trúc demo

```mermaid
flowchart TD
    U[Giáo viên - tài khoản demo] --> FE[Next.js frontend<br/>form · workspace · review · export]
    FE --> API[FastAPI trong src/]
    API --> R1[1. Generate từng module]
    API --> R2[2. Quality check + evidence]
    API --> R3[3. Xuất DOCX]
    R1 & R2 & R3 --> SB[(Supabase<br/>Auth · Postgres seed synthetic · Storage)]
    R1 -. gọi .-> C[Claude API]
    R2 -. gọi .-> C
    GD2[Giai đoạn 2: thêm queue trước worker · pgvector · upload thật]
    style GD2 stroke-dasharray: 5 5
```

## 4. Phạm vi demo: thật / giả lập / để sau

| Build thật | Giả lập bằng synthetic | Để giai đoạn 2 |
|---|---|---|
| Đăng nhập Supabase (email/password) | Tài liệu bài học seed sẵn trong DB | Queue + AI worker riêng |
| Form nhập ngữ cảnh bài học | Mẫu giáo án chuẩn lưu dạng JSON cấu trúc | RAG thật (pgvector, rerank) |
| Generate giáo án theo module, load dần từng khối | Rubric seed sẵn | Upload + parse DOCX/PDF |
| Editor textarea từng khối | Tài khoản demo (1 GV, 1 tổ trưởng) | Phân quyền role chi tiết (RLS) |
| Review panel: pass/warn/fail + evidence + format similarity theo nhóm (FR-06) | "Trích xuất rubric" = đọc JSON đã chuẩn hoá sẵn | Library, versioning, feedback diff (FR-09, FR-10) |
| Export DOCX | Output dự phòng pre-generated | PDF/PPT export, dashboard metrics |
| (Stretch — chỉ khi team ≥ 2 dev code; nếu không, cắt từ đầu) Nút biến thể 3 mức — FR-05 | | |

## 5. Bộ synthetic data cần chuẩn bị (≈1 giờ, sinh bằng Claude)

- [ ] 2–3 tài liệu bài học Toán THPT **tự viết** (vd. lớp 10, chủ đề hàm số bậc hai/phương trình bậc hai) — không copy SGK để tránh rủi ro bản quyền (mục 8.1 PRD)
- [ ] 1 mẫu giáo án chuẩn dạng JSON, section theo cấu trúc CV 5512 quen thuộc với GV THPT: Mục tiêu, Khởi động, Hình thành kiến thức mới, Luyện tập, Vận dụng, Đánh giá, Bài tập về nhà, Khó khăn dự kiến
- [ ] 1 rubric 6–8 tiêu chí, map vào các nhóm kiểm tra ở bảng 5.4.1 PRD
- [ ] 1–2 tài khoản demo + 1 project mẫu tạo sẵn
- [ ] 1 output hoàn chỉnh pre-generated làm fallback ("demo mode")

## 6. DB tối thiểu (Postgres/Supabase)

```sql
-- profiles: mở rộng từ auth.users
create table profiles (
  id uuid primary key references auth.users,
  full_name text,
  role text default 'teacher'          -- teacher | lead
);

create table projects (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid references profiles(id),
  grade text,
  unit text,
  objectives text,
  skills text[],
  duration_min int default 45,
  class_context text,
  created_at timestamptz default now()
);

create table source_documents (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid references profiles(id),
  doc_type text,                       -- lesson_material | template | rubric
  grade text,
  unit text,
  title text,
  content jsonb,                       -- mẫu chuẩn & rubric lưu JSON cấu trúc
  created_at timestamptz default now()
);

create table outputs (
  id uuid primary key default gen_random_uuid(),
  project_id uuid references projects(id),
  modules jsonb,                       -- từng khối giáo án/học liệu
  checklist jsonb,                     -- kết quả checker + evidence
  status text default 'draft',         -- draft | approved | exported
  model text,
  prompt_version text,
  token_cost numeric,
  created_at timestamptz default now()
);
```

Lưu `model`, `prompt_version`, `token_cost` ngay từ demo — gần như miễn phí mà phục vụ thẳng NFR-05/NFR-06 về sau.

## 7. JSON schema gợi ý

**Output của một module** (mỗi call generate trả về một khối):

```json
{
  "module": "khoi_dong",
  "title": "Ôn tập về hàm số bậc nhất và đồ thị",
  "duration_min": 5,
  "teacher_activities": ["..."],
  "student_activities": ["..."],
  "materials": ["..."],
  "source_refs": ["doc_id#section"]
}
```

**Output của checker** (tái hiện bảng 5.4.2–5.4.3 PRD):

```json
{
  "criteria": [
    {
      "name": "Có bài tập về nhà",
      "status": "fail",
      "evidence_in_draft": null,
      "evidence_in_template": "Mẫu chuẩn có mục Homework",
      "suggested_fix": "Thêm phần bài tập về nhà 3-5 phút"
    }
  ],
  "format_similarity": {
    "heading_match": 90,
    "section_order": 80,
    "required_fields": 75,
    "activity_table": 65,
    "assessment_section": 90,
    "overall": 80
  }
}
```

Quy ước `status`: `pass` | `warn` | `fail`.

## 8. Kế hoạch 4 ngày

| Ngày | Việc chính | Definition of done |
|---|---|---|
| **1** | Đổi `requirements.txt` sang `anthropic` + sửa env CI; dựng endpoint FastAPI khung trong `src/`; dựng Next.js frontend + Supabase; tạo 4 bảng; seed synthetic data; form nhập ngữ cảnh (theo Phụ lục B PRD) | CI xanh; đăng nhập được; tạo project; tài liệu nguồn hiện đúng theo lớp/unit |
| **2** | Schema từng module; endpoint generate gọi Claude tuần tự, UI load dần từng khối; editor textarea từng khối; **test công thức Toán (Unicode) + ngôn ngữ Toán–Việt trước khi nghỉ** | Bấm generate → các module hiện dần; sửa và lưu được từng khối; công thức hiển thị đúng |
| **3** | Checker call + review panel (pass/warn/fail, evidence hai phía, similarity theo nhóm); export DOCX bằng `python-docx`, test với bài có công thức; deploy lần đầu (Render/Railway + Vercel) | Bảng review giống mục 5.4.2 PRD; file DOCX có công thức mở đúng trong Word; Live URL hoạt động |
| **4** | Tài khoản demo; output fallback; kịch bản demo; chạy thử end-to-end ≥ 2 lần **trên bản deploy**; (stretch, chỉ khi team ≥ 2 dev) nút biến thể 3 mức | Demo trơn tru từ đăng nhập đến mở file DOCX; có phương án khi API lỗi |

## 9. Kịch bản demo 5 phút

1. Đăng nhập tài khoản giáo viên → dashboard.
2. Tạo project: lớp 10, chủ đề (vd. hàm số bậc hai), mục tiêu, kỹ năng trọng tâm.
3. Bấm generate — các module hiện lần lượt; vừa hiện vừa nói về việc nội dung bám nguồn đã nạp.
4. **Wow #1:** mở review panel — bảng tiêu chí pass/warn/fail kèm evidence hai phía và format similarity theo từng nhóm.
5. **Wow #2:** chỉ vào mục Fail "thiếu bài tập về nhà" → áp gợi ý sửa → re-check → chuyển Pass.
6. Export DOCX, mở file. Câu chốt: "AI chỉ tạo nháp có căn cứ — giáo viên duyệt mới là bản cuối."

Khoảnh khắc bán hàng nằm ở bước 4–5, vì đó là thứ chatbot thuần không làm được.

## 10. Lộ trình sau demo (PA0 → PA2)

| Thành phần | Demo (PA0) | Bản thật (PA2) | Cách chuyển |
|---|---|---|---|
| Retrieval | Context stuffing | pgvector + metadata filter + rerank (FR-11) | Thay ruột `retrieveContext()` |
| Generation | FastAPI gọi Claude đồng bộ | Thêm job queue trước FastAPI worker hiện có | Chỉ thêm queue; prompt/schema/code worker giữ nguyên |
| Nguồn tài liệu | Seed sẵn | Upload + parse + metadata tagging (FR-02) | Thêm pipeline ingest |
| Auth | Email/password + owner check | RLS theo role GV/tổ trưởng (NFR-01) | Viết RLS policy trên bảng hiện có |
| Checker | 1 call LLM | Checker + rule-based + ngưỡng HITL (mục 7.2 PRD) | Mở rộng schema checker hiện tại |
| Eval | Cảm quan | Test set 20–30 bài + human eval | Dùng log model/prompt_version đã lưu sẵn |

Giữ nguyên qua mọi giai đoạn: Supabase, schema DB, JSON schema, prompt, UI, code FastAPI trong `src/`.

## 11. Rủi ro demo và cách đỡ

| Rủi ro | Cách đỡ |
|---|---|
| API lỗi/chậm giữa buổi demo | Bật "demo mode" → load output pre-generated từ DB |
| Output lẫn lộn Toán học–Việt | Chốt trong prompt: nội dung dạy bằng ký hiệu/công thức Toán chuẩn, ghi chú sư phạm bằng tiếng Việt; test trước cuối ngày 2 |
| Công thức THPT (căn, mũ, log, lượng giác, vectơ) vỡ khi hiển thị/export — `python-docx` không hỗ trợ equation (OMML) | Chốt trong prompt: chỉ dùng ký hiệu Unicode thuần (`x²`, `√`, `Δ`, `log`, `sin`), cấm LaTeX/MathML; test export bài có công thức ngay cuối ngày 2 |
| DOCX vỡ format | Giữ template đơn giản; test mở bằng cả Word và Google Docs |
| Cháy thời gian | Cắt theo thứ tự: biến thể 3 mức → editor đẹp → dashboard. Không bao giờ cắt review panel |

## 12. Việc làm ngay hôm nay

- [ ] Đổi `requirements.txt`: bỏ `langchain-openai`, thêm `anthropic` + `python-docx`; sửa env CI sang `ANTHROPIC_API_KEY`
- [ ] Tạo project Supabase; thêm frontend Next.js vào repo (giữ backend FastAPI trong `src/`)
- [ ] Sinh bộ synthetic data (mục 5) bằng Claude — chủ đề Toán THPT lớp 10
- [ ] Chốt danh sách module sẽ generate và JSON schema (mục 7)
- [ ] Viết stub 4 hàm trong `src/services/`: `retrieve_context()`, `generate_module()`, `check_quality()`, `build_docx()` để chia việc trong team
