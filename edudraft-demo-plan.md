# EduDraft AI — Kế hoạch demo MVP 3–4 ngày (PA0)

**Ngày lập:** 10/06/2026 · **Căn cứ:** PRD v1.1 (06/06/2026)

**Mục tiêu:** Có bản demo chạy được end-to-end với synthetic data trong 3–4 ngày, thiết kế sẵn đường tiến hoá lên kiến trúc PA2 (Supabase + AI worker Python) mà không phải viết lại.

---

## 1. Nguyên tắc cắt gọt

1. Chỉ build thật những gì tạo "wow" khi demo: generate có căn cứ, review panel với evidence (FR-06), export DOCX.
2. Mọi thứ khác giả lập bằng synthetic data seed sẵn — đặc biệt là phần upload/parse tài liệu (tốn cả ngày, không tạo wow).
3. Mọi quyết định kỹ thuật phải có đường nâng cấp rõ ràng (xem mục 10), tránh code vứt đi.
4. Demo ≠ MVP của PRD: tiêu chí nghiệm thu ở mục 7.3 PRD áp dụng cho pilot, không áp cho bản demo này.

## 2. Kiến trúc demo (PA0)

| Hạng mục | Lựa chọn | Lý do |
|---|---|---|
| Codebase | 1 app Next.js (App Router) | Nhanh nhất; UI trông như sản phẩm thật khi demo cho stakeholder |
| Auth · DB · Storage | Supabase | FR-00 là P0; email/password + tài khoản seed sẵn; RLS chi tiết để sau |
| LLM | Claude API, gọi thẳng từ API routes | Quy mô demo không cần worker riêng |
| Retrieval | Context stuffing theo metadata — không vector DB | 3–5 tài liệu synthetic nhét vừa prompt; vẫn demo được grounding + evidence |
| Generation | Nhiều call ngắn theo từng module, stream về UI | Tránh 1 call 90 giây; không cần queue; cảm nhận nhanh (tinh thần NFR-03) |
| Quality check | 1 call riêng trả JSON checklist + evidence | Tái hiện đúng bảng 5.4.2–5.4.3 của PRD |
| Export | Thư viện `docx` (npm), template cố định | FR-08 ở mức demo |
| Deploy | Local hoặc Railway/Render | Né timeout serverless với call dài |

**Hai quyết định then chốt:**

1. **`retrieveContext()` là một hàm riêng ngay từ ngày 1.** Bản demo: chọn tài liệu theo metadata (lớp, unit) rồi trả nguyên văn. Bản thật: thay ruột bằng pgvector + rerank. Code gọi nó không thay đổi.
2. **Generate theo module rời:** objectives → tiến trình/warm-up → activities → worksheet → quiz → đáp án. Mỗi call dưới 30 giây, UI hiển thị dần từng khối.

## 3. Sơ đồ kiến trúc demo

```mermaid
flowchart TD
    U[Giáo viên - tài khoản demo] --> FE[Next.js app<br/>form · workspace · review · export]
    FE --> R1[1. Generate từng module]
    FE --> R2[2. Quality check + evidence]
    FE --> R3[3. Xuất DOCX]
    R1 & R2 & R3 --> SB[(Supabase<br/>Auth · Postgres seed synthetic · Storage)]
    R1 -. gọi .-> C[Claude API]
    R2 -. gọi .-> C
    GD2[Giai đoạn 2: queue · worker riêng · pgvector · upload thật]
    style GD2 stroke-dasharray: 5 5
```

## 4. Phạm vi demo: thật / giả lập / để sau

| Build thật | Giả lập bằng synthetic | Để giai đoạn 2 |
|---|---|---|
| Đăng nhập Supabase (email/password) | Tài liệu bài học seed sẵn trong DB | Queue + AI worker riêng |
| Form nhập ngữ cảnh bài học | Mẫu giáo án chuẩn lưu dạng JSON cấu trúc | RAG thật (pgvector, rerank) |
| Generate giáo án theo module + stream | Rubric seed sẵn | Upload + parse DOCX/PDF |
| Editor textarea từng khối | Tài khoản demo (1 GV, 1 tổ trưởng) | Phân quyền role chi tiết (RLS) |
| Review panel: pass/warn/fail + evidence + format similarity theo nhóm (FR-06) | "Trích xuất rubric" = đọc JSON đã chuẩn hoá sẵn | Library, versioning, feedback diff (FR-09, FR-10) |
| Export DOCX | Output dự phòng pre-generated | PDF/PPT export, dashboard metrics |
| (Stretch) Nút biến thể 3 mức — FR-05 | | |

## 5. Bộ synthetic data cần chuẩn bị (≈1 giờ, sinh bằng Claude)

- [ ] 2–3 tài liệu bài học Anh Văn THCS **tự viết** (vd. lớp 7, chủ đề food/travel) — không copy SGK để tránh rủi ro bản quyền (mục 8.1 PRD)
- [ ] 1 mẫu giáo án chuẩn dạng JSON với các section: Objectives, Warm-up, Presentation, Practice, Production, Assessment, Homework, Anticipated difficulties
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
  "module": "warm_up",
  "title": "Vocabulary guessing game",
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
      "name": "Có homework",
      "status": "fail",
      "evidence_in_draft": null,
      "evidence_in_template": "Mẫu chuẩn có mục Homework",
      "suggested_fix": "Thêm phần homework 3-5 phút"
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
| **1** | Dựng Next.js + Supabase; tạo 4 bảng; seed synthetic data; form nhập ngữ cảnh (theo Phụ lục B PRD) | Đăng nhập được; tạo project; tài liệu nguồn hiện đúng theo lớp/unit |
| **2** | Schema từng module; route generate gọi Claude tuần tự + stream; editor textarea từng khối | Bấm generate → các module hiện dần; sửa và lưu được từng khối |
| **3** | Checker call + review panel (pass/warn/fail, evidence hai phía, similarity theo nhóm); export DOCX | Bảng review giống mục 5.4.2 PRD; file DOCX mở được trong Word |
| **4** | Tài khoản demo; output fallback; kịch bản demo; chạy thử end-to-end ≥ 2 lần; (stretch) nút biến thể 3 mức | Demo trơn tru từ đăng nhập đến mở file DOCX; có phương án khi API lỗi |

## 9. Kịch bản demo 5 phút

1. Đăng nhập tài khoản giáo viên → dashboard.
2. Tạo project: lớp 7, unit, mục tiêu, kỹ năng trọng tâm.
3. Bấm generate — các module stream lần lượt; vừa hiện vừa nói về việc nội dung bám nguồn đã nạp.
4. **Wow #1:** mở review panel — bảng tiêu chí pass/warn/fail kèm evidence hai phía và format similarity theo từng nhóm.
5. **Wow #2:** chỉ vào mục Fail "thiếu Homework" → áp gợi ý sửa → re-check → chuyển Pass.
6. Export DOCX, mở file. Câu chốt: "AI chỉ tạo nháp có căn cứ — giáo viên duyệt mới là bản cuối."

Khoảnh khắc bán hàng nằm ở bước 4–5, vì đó là thứ chatbot thuần không làm được.

## 10. Lộ trình sau demo (PA0 → PA2)

| Thành phần | Demo (PA0) | Bản thật (PA2) | Cách chuyển |
|---|---|---|---|
| Retrieval | Context stuffing | pgvector + metadata filter + rerank (FR-11) | Thay ruột `retrieveContext()` |
| Generation | Call trực tiếp trong API route | AI worker FastAPI + job queue | Bê nguyên prompt/schema sang worker |
| Nguồn tài liệu | Seed sẵn | Upload + parse + metadata tagging (FR-02) | Thêm pipeline ingest |
| Auth | Email/password + owner check | RLS theo role GV/tổ trưởng (NFR-01) | Viết RLS policy trên bảng hiện có |
| Checker | 1 call LLM | Checker + rule-based + ngưỡng HITL (mục 7.2 PRD) | Mở rộng schema checker hiện tại |
| Eval | Cảm quan | Test set 20–30 bài + human eval | Dùng log model/prompt_version đã lưu sẵn |

Giữ nguyên qua mọi giai đoạn: Supabase, schema DB, JSON schema, prompt, UI.

## 11. Rủi ro demo và cách đỡ

| Rủi ro | Cách đỡ |
|---|---|
| API lỗi/chậm giữa buổi demo | Bật "demo mode" → load output pre-generated từ DB |
| Output lẫn lộn Anh–Việt | Chốt trong prompt: nội dung dạy bằng tiếng Anh, ghi chú sư phạm bằng tiếng Việt; test trước cuối ngày 2 |
| DOCX vỡ format | Giữ template đơn giản; test mở bằng cả Word và Google Docs |
| Cháy thời gian | Cắt theo thứ tự: biến thể 3 mức → editor đẹp → dashboard. Không bao giờ cắt review panel |

## 12. Việc làm ngay hôm nay

- [ ] Tạo project Supabase + repo Next.js
- [ ] Sinh bộ synthetic data (mục 5) bằng Claude
- [ ] Chốt danh sách module sẽ generate và JSON schema (mục 7)
- [ ] Viết stub 4 hàm `retrieveContext()`, `generateModule()`, `checkQuality()`, `buildDocx()` để chia việc trong team
