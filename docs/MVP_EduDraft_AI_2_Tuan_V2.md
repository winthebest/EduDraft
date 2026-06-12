# MVP EduDraft AI - Kế Hoạch 2 Tuần Cho Môn Hóa

## 1. Tóm Tắt MVP

EduDraft AI là web app hỗ trợ giáo viên Hóa học tạo nhanh bản nháp giáo án 45 phút và học liệu đi kèm. Sản phẩm không hoạt động như một chatbot tự do, mà là một workflow có kiểm soát: giáo viên nhập thông tin bài học, chọn hoặc upload tài liệu nguồn, AI tạo bản nháp theo từng module, hệ thống kiểm tra chất lượng bằng checklist, giáo viên chỉnh sửa và export file DOCX.

Trong phạm vi 2 tuần, MVP tập trung vào giáo viên Hóa học cấp THCS, ưu tiên lớp 8-9. Đây là phạm vi vừa đủ hẹp để demo được giá trị thật: tạo giáo án, phiếu học tập, câu hỏi kiểm tra nhanh, gợi ý thí nghiệm hoặc mô phỏng, bài tập tính toán cơ bản và checklist an toàn/chất lượng.

Mục tiêu của MVP trong 2 tuần là tạo được một luồng demo hoàn chỉnh:

```text
Đăng nhập demo
-> Xem dashboard lesson projects
-> Tạo lesson project mới
-> Nhập thông tin bài học Hóa học
-> Thêm tài liệu nguồn hoặc template
-> Generate lesson draft
-> Xem/chỉnh sửa giáo án, phiếu học tập, câu hỏi kiểm tra, đáp án, slide outline
-> Xem quality checklist
-> Duyệt và export DOCX
```

## 2. Câu Chốt Sản Phẩm

EduDraft AI giúp giáo viên Hóa học tạo nhanh bản nháp giáo án 45 phút và học liệu đi kèm từ mục tiêu bài học, tài liệu nguồn và yêu cầu lớp học, đồng thời cung cấp checklist chất lượng để giáo viên kiểm soát tính đúng đắn, tính an toàn, mức độ phù hợp và export bản cuối.

## 3. Người Dùng Mục Tiêu

Người dùng chính của MVP là giáo viên Hóa học cấp THCS, ưu tiên lớp 8 và lớp 9.

Nhóm người dùng ưu tiên:

- Giáo viên mới cần dàn ý bài dạy, cấu trúc hoạt động, câu hỏi gợi mở và checklist để bắt đầu nhanh.
- Giáo viên có kinh nghiệm nhưng thiếu thời gian tạo phiếu học tập, câu hỏi kiểm tra nhanh và slide outline.
- Giáo viên dạy lớp có trình độ không đồng đều, cần bài tập phân hóa theo 3 mức.
- Giáo viên cần gợi ý thí nghiệm an toàn, hiện tượng dự kiến, câu hỏi quan sát và phương án thay thế nếu thiếu dụng cụ.

Người dùng phụ trong giai đoạn sau:

- Tổ trưởng chuyên môn cần xem rubric, format alignment và thư viện học liệu Hóa học.
- Admin trường cần quản lý tài khoản, tài liệu và quyền truy cập.

## 4. Vấn Đề Cần Giải Quyết

Giáo viên Hóa học thường mất nhiều thời gian ngoài giờ để biến mục tiêu bài học, tài liệu SGK, thí nghiệm minh họa và mẫu giáo án thành giáo án đầy đủ, hoạt động lớp học, phiếu học tập, câu hỏi kiểm tra, đáp án và slide outline. Với môn Hóa, giáo viên còn phải kiểm tra tính đúng đắn của phương trình phản ứng, hiện tượng thí nghiệm, điều kiện an toàn, mức độ phù hợp của bài tập tính toán và tính khả thi trong lớp học thật.

Pain points ưu tiên:

- Bắt đầu từ trang trắng khi soạn giáo án.
- Mất thời gian chuyển một nội dung Hóa học thành nhiều loại học liệu.
- Khó tạo bài tập phân hóa cho nhóm yếu, trung bình và khá giỏi.
- Cần rà soát phương trình phản ứng, đáp án bài tập, hiện tượng thí nghiệm và lưu ý an toàn.
- Cần kiểm tra nhanh xem giáo án có đủ mục tiêu, hoạt động, thí nghiệm/mô phỏng, đánh giá, homework và đáp án không.
- Cần output dễ chỉnh sửa và export thành file Word quen thuộc.

## 5. Mục Tiêu MVP Trong 2 Tuần

MVP cần chứng minh 4 giá trị:

1. Giáo viên có thể tạo bản nháp giáo án Hóa học nhanh hơn so với soạn từ đầu.
2. Output đủ cấu trúc để giáo viên sửa tiếp, không chỉ là đoạn văn chung chung.
3. Có checklist giúp giáo viên nhận ra phần nào còn thiếu hoặc cần kiểm tra kỹ trước khi export.
4. Có workflow từ input đến DOCX để demo được end-to-end.

Tiêu chí thành công của demo:

- Tạo được lesson project mới.
- Sinh được giáo án 45 phút cho một bài Hóa học lớp 8 hoặc lớp 9.
- Sinh được ít nhất 2 học liệu đi kèm: phiếu học tập và câu hỏi kiểm tra nhanh.
- Có đáp án hoặc hướng dẫn chấm cho câu hỏi/bài tập.
- Có gợi ý thí nghiệm, mô phỏng hoặc hoạt động quan sát phù hợp nếu bài học cần.
- Có checklist `pass / warn / fail`.
- Giáo viên sửa được nội dung trong editor.
- Export được DOCX không lỗi nghiêm trọng.

## 6. Phạm Vi P0

### 6.1 Auth Demo

MVP chỉ cần auth đơn giản để có user context.

Cần có:

- Đăng nhập bằng demo account hoặc form email/password local.
- Đăng xuất.
- Mỗi project gắn với một user owner.

Chưa cần:

- Role admin hoặc tổ trưởng phức tạp.
- OAuth Google/Microsoft.
- Forgot password.
- Multi-school permission.

### 6.2 Dashboard Lesson Projects

Dashboard hiển thị danh sách lesson projects của user.

Mỗi project cần có:

- Tên project.
- Grade level.
- Unit/topic.
- Trạng thái: `draft`, `reviewed`, `exported`.
- Thời gian tạo/cập nhật.
- Nút mở editor.
- Nút tạo project mới.

### 6.3 Lesson Input Form

Form tạo project mới gồm các trường bắt buộc:

- Project name.
- Subject: mặc định là Chemistry / Hóa học.
- Grade level: 8 hoặc 9.
- Duration: mặc định 45 minutes.
- Unit/topic.
- Lesson objectives.
- Key concepts: khái niệm trọng tâm, công thức, phương trình phản ứng, hiện tượng cần quan sát.
- Lesson type: lý thuyết, luyện tập, thực hành/thí nghiệm, ôn tập.
- Student level: basic, mixed, advanced.
- Classroom context: sĩ số, thiết bị, hóa chất/dụng cụ có sẵn, giới hạn an toàn, ghi chú khác.
- Output options: lesson plan, worksheet, quick quiz, answer key, slide outline.

### 6.4 Source Input / RAG-lite

Trong 2 tuần, không làm RAG pipeline đầy đủ. Làm RAG-lite để demo grounding.

Cần có:

- Cho giáo viên paste nội dung tài liệu nguồn vào textarea.
- Hoặc upload file `.txt` / `.md`.
- Lưu nội dung tài liệu theo project.
- Chia chunk đơn giản theo heading hoặc đoạn văn.
- Truy xuất top chunks bằng keyword matching. Embedding chuyển hẳn sang giai đoạn sau, không nằm trong P0.
- Hiển thị danh sách source chunks đã được dùng.

Nguồn tài liệu mẫu nên có:

- Trích đoạn bài học Hóa học lớp 8 hoặc 9.
- Mẫu giáo án của tổ chuyên môn.
- Danh sách khái niệm/công thức/phương trình phản ứng.
- Mô tả thí nghiệm hoặc mô phỏng.
- Bài tập mẫu và đáp án.

Chưa cần:

- PDF/DOCX parsing đầy đủ.
- Hybrid search phức tạp.
- Reranking nâng cao.
- Permission theo thư viện tổ chuyên môn.

### 6.5 AI Draft Generator

AI generator nhận lesson context và source chunks, sau đó trả về output có schema cố định.

Output bắt buộc:

- Lesson overview.
- Objectives.
- Key concepts.
- Chemical equations hoặc formulas nếu có.
- 45-minute procedure.
- Teacher activities / student activities.
- Materials, chemicals, equipment.
- Lab safety notes nếu có thí nghiệm.
- Differentiation.
- Worksheet.
- Quick quiz 5-10 câu.
- Answer key / solution guide.
- Slide outline.
- Homework.

Yêu cầu output:

- Có cấu trúc rõ ràng theo module.
- Dễ render lên UI.
- Dễ sửa từng module.
- Generator tách thành 3 lần gọi LLM theo nhóm module (xem mục 10) để JSON ngắn, ổn định, dễ retry từng phần.
- Có fallback mock output riêng cho từng lần gọi nếu chưa có API key hoặc call lỗi.
- Luôn ghi rõ đây là bản nháp cần giáo viên kiểm tra chuyên môn và an toàn trước khi dùng.

### 6.6 Quality Checklist

Quality checklist ở MVP là rule-based trước, có thể bổ sung LLM-assisted nếu kịp.

Checklist bắt buộc:

| Tiêu chí | Kết quả |
|---|---|
| Có lesson objectives | pass/warn/fail |
| Có warm-up hoặc activity mở bài | pass/warn/fail |
| Có key concepts / kiến thức trọng tâm | pass/warn/fail |
| Có phương trình/công thức cần dùng nếu bài học yêu cầu | pass/warn/fail |
| Có main activities | pass/warn/fail |
| Có teacher/student activities | pass/warn/fail |
| Có thí nghiệm, mô phỏng hoặc hoạt động quan sát nếu phù hợp | pass/warn/fail |
| Có safety notes nếu có thí nghiệm/hóa chất | pass/warn/fail |
| Có assessment/quiz | pass/warn/fail |
| Có answer key / solution guide | pass/warn/fail |
| Có differentiation | pass/warn/fail |
| Có homework | pass/warn/fail |
| Tổng thời lượng gần 45 phút | pass/warn/fail |

Mỗi checklist item cần có:

- Status.
- Giải thích ngắn.
- Evidence từ output nếu có.
- Gợi ý sửa nếu `fail` hoặc `warn`.

Riêng tiêu chí "Tổng thời lượng gần 45 phút" được tính tự động từ trường `duration_minutes` của từng bước trong `procedure` (xem schema mục 10), không cần LLM đánh giá.

### 6.7 Review & Editor

Editor cần đủ để giáo viên sửa output.

Cần có:

- Hiển thị từng module của lesson draft.
- Cho sửa bằng textarea hoặc editor đơn giản.
- Lưu thay đổi.
- Nút regenerate/rewrite có thể để P1 nếu không kịp.
- Nút mark as reviewed/approved.
- Cảnh báo rõ: nội dung thí nghiệm, hóa chất và đáp án cần giáo viên kiểm tra trước khi sử dụng.

### 6.8 Export DOCX

Export DOCX là deliverable quan trọng cho demo.

DOCX cần có:

- Title/project info.
- Lesson objectives.
- Key concepts / formulas / chemical equations.
- Lesson procedure.
- Materials, chemicals, equipment.
- Safety notes.
- Worksheet.
- Quick quiz.
- Answer key / solution guide.
- Slide outline.
- Quality checklist summary.

Render công thức hóa học:

- Công thức và phương trình phải hiển thị chỉ số dưới đúng chuẩn: H₂SO₄, Fe₃O₄, không để dạng "H2SO4".
- Trên UI dùng ký tự Unicode subscript hoặc thẻ `<sub>`.
- Trong DOCX dùng run subscript của python-docx.
- Mũi tên phản ứng dùng ký tự `→`, điều kiện phản ứng (nhiệt độ, xúc tác) ghi dạng text kèm theo.

Điều kiện export:

- Cho phép export khi project đã có draft.
- Nếu checklist có `fail`, vẫn cho export trong MVP nhưng hiển thị cảnh báo.
- Trong bản sau có thể bắt buộc teacher approval trước khi export final.

## 7. Ngoài Phạm Vi MVP

Không làm trong 2 tuần:

- Agent tự chủ.
- Tích hợp LMS/SIS.
- Xử lý điểm số hoặc dữ liệu học sinh cá nhân.
- Hỗ trợ tất cả môn học.
- Kiểm chứng tự động tuyệt đối mọi phương trình hóa học.
- Tự động xác nhận an toàn thí nghiệm thay giáo viên.
- Full rubric extraction từ file mẫu giáo án.
- Format similarity score nâng cao.
- Dashboard analytics.
- Feedback diff giữ/sửa/bỏ.
- Library tổ chuyên môn.
- Multi-role permission chi tiết.
- Export PDF/PPTX đầy đủ.

## 8. Kiến Trúc Đề Xuất

### 8.1 Stack

Stack phù hợp với repo hiện tại:

| Layer | Đề xuất |
|---|---|
| Backend | FastAPI |
| Agent/workflow | LangGraph (yêu cầu của chương trình), mỗi lần gọi LLM là một node |
| LLM | OpenAI-compatible API, có mock fallback theo từng node |
| Database | SQLite |
| RAG-lite | Local chunks + keyword retrieval (embedding để giai đoạn sau) |
| Frontend | Frontend riêng (HTML/JS tĩnh hoặc React nhẹ) gọi REST API |
| Export | python-docx |
| Test | pytest |

Quyết định đã chốt: giữ FastAPI làm core, frontend tách riêng gọi 12 REST endpoints ở mục 9. Bộ endpoints này là hợp đồng cố định giữa frontend và backend, chốt xong Day 1 và không đổi giữa chừng.

### 8.2 Module Backend

Đề xuất cấu trúc source:

```text
src/
  api/
    routes.py
    lesson_routes.py
    auth_routes.py
  agents/
    graph.py
    state.py
    nodes/
  services/
    llm.py
    generator.py
    retrieval.py
    checklist.py
    export_docx.py
  models/
    schemas.py
  storage/
    database.py
    repositories.py
frontend/
  index.html / app chính
  pages: login, dashboard, lesson form, editor, export
```

### 8.3 Data Model Tối Thiểu

Bảng `users`:

- id
- email
- display_name
- password_hash hoặc demo_token
- created_at

Bảng `lesson_projects`:

- id
- owner_id
- title
- subject
- grade_level
- duration_minutes
- unit_topic
- objectives
- key_concepts
- lesson_type
- student_level
- classroom_context
- available_materials
- safety_constraints
- status
- created_at
- updated_at

Bảng `documents`:

- id
- project_id
- owner_id
- filename
- content
- metadata_json
- created_at

Bảng `drafts`:

- id
- project_id
- content_json
- checklist_json
- source_chunks_json
- status
- created_at
- updated_at

## 9. API Đề Xuất

Endpoints P0:

```text
GET  /health
POST /api/v1/auth/login
POST /api/v1/auth/logout
GET  /api/v1/projects
POST /api/v1/projects
GET  /api/v1/projects/{project_id}
PUT  /api/v1/projects/{project_id}
POST /api/v1/projects/{project_id}/documents
POST /api/v1/projects/{project_id}/generate
GET  /api/v1/projects/{project_id}/draft
PUT  /api/v1/projects/{project_id}/draft
POST /api/v1/projects/{project_id}/checklist
GET  /api/v1/projects/{project_id}/export.docx
```

## 10. AI Workflow

Workflow generator chạy trên LangGraph, mỗi bước là một node. Generator tách thành 3 lần gọi LLM theo nhóm module để JSON mỗi lần ngắn, ổn định và retry được từng phần thay vì regenerate toàn bộ:

```text
Input validation
-> Normalize lesson context
-> Retrieve source chunks (keyword matching)
-> Call 1: lesson core
   (overview, objectives, key concepts, chemical equations,
    procedure, materials, safety notes, differentiation)
-> Call 2: học liệu
   (worksheet, slide outline, homework)
-> Call 3: quiz + answer key
-> Merge + validate JSON từng call
-> Run checklist
-> Save draft
-> Return draft + checklist + evidence
```

Quy tắc xử lý lỗi:

- Mỗi call parse JSON độc lập; lỗi call nào retry call đó tối đa 1 lần.
- Retry vẫn lỗi thì dùng mock fallback cho riêng nhóm module đó và đánh dấu `warn` trong checklist.
- Call 2 và Call 3 nhận output của Call 1 làm context để học liệu và quiz bám sát procedure.

Prompt nên ép output thành JSON. Schema gộp sau khi merge:

```json
{
  "lesson_overview": "...",
  "objectives": [],
  "key_concepts": [],
  "chemical_equations": [],
  "procedure": [
    {
      "phase": "Warm-up",
      "duration_minutes": 5,
      "teacher_activity": "...",
      "student_activity": "..."
    }
  ],
  "materials": [],
  "safety_notes": [],
  "worksheet": [],
  "quiz": [],
  "answer_key": [],
  "slide_outline": [],
  "homework": "...",
  "differentiation": {
    "basic": "...",
    "standard": "...",
    "advanced": "..."
  }
}
```

Trường `duration_minutes` trong từng bước `procedure` là bắt buộc để checklist tính tổng thời lượng 45 phút tự động.

## 11. UI Screens

### 11.1 Login

Mục tiêu:

- User vào được app bằng demo account.
- Không cần auth phức tạp.

### 11.2 Dashboard

Mục tiêu:

- Xem danh sách projects.
- Tạo project mới.
- Mở project cũ.

### 11.3 Lesson Input Form

Mục tiêu:

- Nhập đầy đủ thông tin để generate.
- Thêm tài liệu nguồn.
- Khai báo hóa chất/dụng cụ có sẵn nếu bài có thí nghiệm.
- Bấm Generate Lesson Plan.

### 11.4 Review & Editor

Mục tiêu:

- Xem output theo module.
- Sửa nội dung.
- Xem checklist bên phải.
- Xem cảnh báo an toàn hoặc cảnh báo thiếu đáp án.
- Lưu và export.

### 11.5 Export

Mục tiêu:

- Tải file DOCX.
- File có format đủ để nộp/demo.

## 12. Kế Hoạch 2 Tuần

### Tuần 1 - Làm Vertical Slice

| Ngày | Việc cần làm | Output |
|---|---|---|
| Day 1 | Cập nhật README/Architecture theo MVP môn Hóa; chốt schema JSON và 12 API endpoints (hợp đồng frontend-backend) | Tài liệu kỹ thuật v1 |
| Day 2 | Tạo SQLite storage và models | CRUD project cơ bản |
| Day 3 | Làm auth demo, API projects và dashboard frontend | Login + danh sách project |
| Day 4 | Làm lesson input form và document input (frontend + API) | Tạo project + lưu source |
| Day 5 | Dựng LangGraph skeleton; làm Call 1 (lesson core) + mock fallback | Sinh được lesson core có cấu trúc |
| Day 6 | Làm Call 2-3 (học liệu, quiz/answer key) + RAG-lite keyword retrieval (nửa ngày) | Draft đầy đủ module + source chunks |
| Day 7 | Nối end-to-end lần 1; buffer xử lý lỗi JSON/parse và retry per-call | Generate được draft hoàn chỉnh từ form |

Lưu ý: Day 5-7 là vùng rủi ro cao nhất. Nếu Day 5 trượt, cắt RAG-lite của Day 6 xuống mức tối thiểu (paste textarea + keyword match thô) để giữ buffer cho generator.

### Tuần 2 - Hoàn Thiện Demo

| Ngày | Việc cần làm | Output |
|---|---|---|
| Day 8 | Làm review/editor theo module (PUT từng module qua API draft) | Sửa và lưu draft |
| Day 9 | Làm quality checklist cho môn Hóa | Pass/warn/fail + evidence |
| Day 10 | Làm export DOCX, gồm subscript công thức hóa học (H₂SO₄) và mũi tên phản ứng | Tải file DOCX |
| Day 11 | Polish UI frontend, loading, error states (nặng hơn vì frontend riêng) | Demo mượt hơn |
| Day 12 | Thêm sample data Hóa học THCS; gửi output mẫu cho 1-2 giáo viên xem | 3-5 bài mẫu |
| Day 13 | Eval với sample cases: chạy lại metrics mục 14 trên 3-5 bài mẫu; thu nhận xét giáo viên | Bảng kết quả test/eval |
| Day 14 | Viết demo script, report, worklog | Sẵn sàng thuyết trình |

## 13. Sample Demo Scenario

Thông tin demo:

- Grade: 8
- Subject: Hóa học
- Duration: 45 minutes
- Unit/topic: Phản ứng hóa học
- Lesson type: Lý thuyết kết hợp hoạt động quan sát/mô phỏng
- Student level: mixed
- Key concepts:
  - Dấu hiệu nhận biết phản ứng hóa học.
  - Chất tham gia và sản phẩm.
  - Cách đọc và mô tả phương trình chữ.
- Objectives:
  - Học sinh nêu được khái niệm phản ứng hóa học.
  - Học sinh nhận biết được một số dấu hiệu có phản ứng hóa học xảy ra.
  - Học sinh phân biệt được hiện tượng vật lí và hiện tượng hóa học qua ví dụ đơn giản.
  - Học sinh hoàn thành được bài tập nhận diện chất tham gia/sản phẩm ở mức cơ bản.

Expected output:

- Lesson plan 45 phút có warm-up, hình thành kiến thức, luyện tập, vận dụng, assessment, homework.
- Phiếu học tập có bảng phân loại hiện tượng vật lí/hóa học.
- Quiz 5 câu có đáp án.
- Gợi ý thí nghiệm/mô phỏng hoặc hoạt động quan sát an toàn.
- Slide outline 6-8 slides.
- Differentiation cho basic/standard/advanced.
- Checklist cảnh báo nếu thiếu safety notes, đáp án hoặc assessment.

## 14. Metrics Đánh Giá MVP

Metrics nên đo trong demo/eval:

| Metric | Cách đo | Target MVP |
|---|---|---|
| Time-to-first-draft | Từ lúc bấm generate đến khi có draft | <= 90 giây |
| Draft completeness | Số module bắt buộc có nội dung | >= 80% |
| Checklist evidence coverage | Số checklist item có evidence | >= 70% trong MVP |
| Export success | Tỷ lệ export DOCX thành công | 100% test cases |
| Answer key coverage | Tỷ lệ câu hỏi/bài tập có đáp án | >= 90% |
| Safety note coverage | Tỷ lệ hoạt động thí nghiệm có ghi chú an toàn | >= 90% nếu có thí nghiệm |
| Teacher usefulness rating | 1-2 giáo viên xem output mẫu (Day 12-13) và chấm 1-5 | >= 4/5 sau chỉnh sửa; bỏ qua metric này nếu không mời được giáo viên trong 2 tuần |

## 15. Rủi Ro Và Cách Giảm Thiểu

| Rủi ro | Tác động | Cách giảm thiểu trong MVP |
|---|---|---|
| AI tạo nội dung chung chung | Demo kém thuyết phục | Form input rõ, prompt schema chặt, sample source tốt |
| LLM trả JSON lỗi hoặc bị cắt cụt | Generator vỡ, trễ Day 5-7 | Tách 3 lần gọi nhỏ, validate + retry từng call, mock fallback per-call |
| Frontend riêng tốn thời gian hơn dự kiến | Trễ Day 3-4, Day 11 | Giữ frontend tối giản (HTML/JS hoặc React nhẹ), bám đúng 12 endpoints, không thêm màn hình ngoài mục 11 |
| AI sai phương trình, sai đáp án | Mất niềm tin, ảnh hưởng chất lượng bài dạy | Answer key cần checklist và teacher review |
| AI gợi ý thí nghiệm không an toàn | Rủi ro nghiêm trọng | Luôn có safety notes, cảnh báo giáo viên duyệt, ưu tiên mô phỏng nếu không chắc |
| Làm RAG quá phức tạp | Trễ deadline | Chỉ làm RAG-lite, ưu tiên workflow end-to-end |
| Export DOCX lỗi format | Demo bị đứt mạch | Làm DOCX template đơn giản trước |
| Thiếu API key | Không demo được AI | Có mock fallback output |

## 16. Deliverables Cuối 2 Tuần

Cần có trước khi nộp/demo:

- Source code chạy đủ luồng MVP.
- README đã viết theo EduDraft AI môn Hóa, không còn là starter template.
- Architecture document theo scope thật.
- Demo video/script.
- Eval report với 3-5 sample lessons Hóa học.
- Worklog/JOURNAL cập nhật theo ngày.
- File DOCX export mẫu.
- AI usage logs nếu chương trình yêu cầu.

## 17. Quyết Định Sản Phẩm

Quyết định cuối cùng cho 2 tuần:

- Làm hình thức workflow product, không làm chatbot.
- Chỉ tập trung môn Hóa học THCS, ưu tiên lớp 8-9.
- Backend FastAPI + frontend riêng; 12 REST endpoints ở mục 9 là hợp đồng cố định, chốt Day 1.
- Generator chạy trên LangGraph (yêu cầu của chương trình), tách 3 lần gọi LLM theo nhóm module, retry và mock fallback theo từng call.
- Chỉ cần auth demo, không cần permission phức tạp.
- RAG-lite chỉ dùng keyword matching; embedding để giai đoạn sau.
- Checklist rule-based là bắt buộc; rubric extraction nâng cao để sau. Tiêu chí 45 phút tính tự động từ `duration_minutes`.
- Công thức hóa học phải render subscript đúng chuẩn trên cả UI và DOCX.
- Luôn có cảnh báo teacher review cho đáp án, phương trình phản ứng và an toàn thí nghiệm.
- DOCX export là deliverable quan trọng hơn dashboard analytics.
- Ưu tiên demo end-to-end hơn là nhiều tính năng rời rạc.

