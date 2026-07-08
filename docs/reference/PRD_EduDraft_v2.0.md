# EduDraft AI — Product Requirements Document (Bản cuối)

**AI Trợ Lý Soạn Giáo Án & Học Liệu Cho Giáo Viên Hóa Học THPT**

| Mục | Thông tin |
|-----|-----------|
| Phiên bản | **v2.0 — Bản cuối (Final)**: chốt môn **Hóa học THPT lớp 10**; workflow **soạn từng bước có duyệt**; stack thật Qwen/DashScope + pgvector; đã deploy beta |
| Ngày | 2026-07-07 |
| Trạng thái | **Final — đã triển khai** (beta 5-10 giáo viên; Live URL Vercel + Render + Supabase) |
| Phạm vi | THPT — môn: **Hóa học lớp 10** |
| Đầu ra chính | Giáo án đã điền đầy đủ theo khung CV 5512 (1+ tiết) + học liệu (phiếu học tập, bài tập, câu hỏi/quiz, đáp án), có rà phương trình hóa học (PTHH) & an toàn, **citation nguồn theo từng ô khung**, export **Word/PDF** |
| Mức giải pháp | Workflow + LLM (có vision) + RAG semantic (pgvector, persistent) + Human-in-the-loop |
| Quyết định sản phẩm | Ship MVP 6 bước + một số P1 đã làm (Tổ chuyên môn, Admin/AI Usage, PDF content guard). Slide Studio **thử nghiệm rồi gỡ**. Agent tự chủ / web research mở giữ ở P2. |

> **Cập nhật chính v2.0 (so với v1.3):**
> - **Đổi phạm vi: Hóa học THPT lớp 10** (thay cho THCS lớp 8-9 ở v1.3) — đã dùng SGK lớp 10 (Cánh Diều/KNTT/CTST).
> - **Stack thực tế đã đổi** (Ch.6): LLM **Alibaba Qwen `qwen3-max`** qua DashScope (OpenAI-compatible) thay `gpt-4o-mini`; embedding **DashScope `text-embedding-v4`** (mặc định, free 1M) / Voyage tùy chọn; OCR **Qwen vision `qwen-vl-plus` + Azure Document Intelligence** (fallback); vector store **pgvector (Postgres) persistent** (Chroma tùy chọn) thay ChromaDB ephemeral; deploy **Vercel (FE) + Render (BE) + Supabase (DB)**.
> - **Hầu hết P0 đã Done**: FR-16 (template), FR-02 (upload PDF/ảnh + vision OCR), FR-18 (nhận diện loại bài), FR-03 (điền template + flow từng bước), FR-13 (safety gate), FR-08 (export Word **+ PDF**).
> - **Thêm FR đã ship (vốn P1/ngoài phạm vi cũ):** FR-19 **Tổ chuyên môn** (chia sẻ/duyệt/nhân bản giáo án nội bộ), FR-20 **Admin & AI Usage** (theo dõi cost/token/lỗi thật, feedback), FR-21 **Kiểm nội dung PDF sau OCR** (verdict mềm + chặn tài liệu lạc môn), FR-11b **citation theo từng ô khung** (Method B truy hồi ngược).
> - **Workflow bước 4 đổi:** từ "sinh giáo án + học liệu **cùng một lượt**" sang **sinh từng bước có duyệt** (khung → đề xuất học liệu → sinh học liệu đã chọn → đồng bộ → review) — one-shot đã gỡ để ổn định tải free tier.
> - **Slide Studio:** dựng thử (sinh slide HTML) rồi **gỡ khỏi sản phẩm** (`FEATURE_SLIDES=false`) — không nằm trong phạm vi bản cuối.
> - **Metrics:** bổ sung **số đo thật** (`eval/results/`): latency p50 44.7s, checklist pass 98.5%, RAGAS faithfulness 0.86, test coverage 85%, availability 100% khi fallback, privacy block 100%.

## Mục lục

1. Bối cảnh và vấn đề cần giải quyết
2. Mục tiêu, non-goals và giả định
3. Người dùng, stakeholder và jobs-to-be-done
4. Workflow hiện tại và workflow sản phẩm
5. Phạm vi và yêu cầu chức năng
6. Yêu cầu AI/RAG, dữ liệu và an toàn
7. Metrics, evaluation và kết quả đo thật
8. Rủi ro, rollout và câu hỏi mở
- Phụ lục A — Problem Statement 9 trường
- Phụ lục B — Cấu trúc giao diện
- Phụ lục C — Glossary
- Phụ lục D — 13 tiêu chí Quality Checklist

---

## Tóm tắt định vị

EduDraft AI là web app dạng **Workflow + LLM (có vision) + RAG + Human-in-the-loop** giúp **giáo viên Hóa học THPT lớp 10** tạo bản nháp giáo án (theo khung CV 5512), học liệu (phiếu học tập, bài tập, câu hỏi kiểm tra nhanh, đáp án) từ ảnh/PDF SGK, mục tiêu bài học và mẫu giáo án chuẩn. Quy trình **soạn từng bước có duyệt**: chọn template → nhập thông tin bài → nạp SGK (OCR + kiểm nội dung) → sinh khung giáo án → đề xuất/sinh học liệu theo từng hoạt động → rà checklist (đặc biệt PTHH & an toàn) → export Word/PDF. Giáo viên luôn giữ quyền kiểm soát: AI chỉ tạo nháp, gợi ý, kiểm tra và chỉ ra evidence + citation nguồn; giáo viên duyệt nội dung cuối cùng trước khi export hoặc sử dụng trên lớp.

Sản phẩm đã **triển khai beta** (Vercel + Render + Supabase), có tài khoản demo, Tổ chuyên môn để chia sẻ nội bộ, trang Admin theo dõi chi phí/độ ổn định LLM, và bộ bằng chứng đánh giá tại `eval/results/`.

---

## 1. Bối cảnh và vấn đề cần giải quyết

Giáo viên phổ thông phải chuyển chương trình, mục tiêu bài học và tài liệu nguồn thành giáo án, hoạt động lớp học và nhiều loại học liệu khác nhau. Công việc này lặp lại hàng tuần, diễn ra nhiều ngoài giờ, nhưng vẫn cần tùy biến theo môn học, lớp học, trình độ học sinh, thời lượng và bối cảnh thiết bị lớp học.

Sản phẩm thu hẹp phạm vi vào **môn Hóa học THPT lớp 10** để kiểm soát chất lượng nguồn dữ liệu, rubric, template giáo án và quy trình đánh giá. Môn Hóa có đặc thù riêng: nhiều **công thức/phương trình phản ứng (PTHH)**, có **thí nghiệm/hóa chất** đòi hỏi lưu ý an toàn — đây vừa là thách thức vừa là điểm khác biệt của sản phẩm.

> **PROBLEM STATEMENT** — Giáo viên THPT môn Hóa học mất nhiều thời gian ngoài giờ để chuyển mục tiêu bài học, tài liệu nguồn (SGK) và mẫu giáo án chuẩn thành giáo án, học liệu, câu hỏi và hoạt động lớp học phù hợp; quy trình này lặp lại thường xuyên, yêu cầu bám đúng khung CV 5512, đảm bảo an toàn thí nghiệm và đúng công thức hóa học, và cần giáo viên kiểm soát chặt chẽ chất lượng chuyên môn, format và tính khả thi trên lớp.

### 1.1 Quick Problem Card

| Trường | Nội dung PRD |
|--------|--------------|
| Problem | Giáo viên mất nhiều thời gian để soạn giáo án, học liệu, câu hỏi và hoạt động lớp học từ mục tiêu/chương trình; output cần bám chuẩn CV 5512, phù hợp trình độ học sinh, đúng format và dễ chỉnh sửa. |
| Actor | Giáo viên THPT môn Hóa học (lớp 10) là primary user. Stakeholder phụ gồm tổ trưởng chuyên môn, ban giám hiệu, học sinh và sinh viên sư phạm Hóa. |
| Current workflow | Đọc chương trình/tài liệu → xác định mục tiêu → tìm tài liệu tham khảo → soạn giáo án/hoạt động → tạo học liệu → rà soát, chỉnh sửa và dạy. |
| Bottleneck | Chuyển đổi mục tiêu/chương trình thành giáo án, hoạt động, học liệu cụ thể, khả thi và đúng khung CV 5512. |
| Impact | Quá tải ngoài giờ, chất lượng học liệu không đồng đều, khó theo đúng mẫu giáo án/tổ chuyên môn, ít thời gian phản hồi cá nhân cho học sinh. |
| Success metric | Giảm thời gian tạo bản nháp; tăng tỷ lệ nội dung được giữ lại sau chỉnh sửa; giảm lỗi nghiêm trọng; tăng alignment với khung 5512; giáo viên quay lại dùng hàng tuần. |
| Direction | Workflow + LLM + RAG + Teacher-in-control; không làm chatbot tự do hay Agent tự chủ. |

### 1.2 Pain points ưu tiên

| Pain point | Biểu hiện | Mức độ |
|------------|-----------|--------|
| Bắt đầu từ trang trắng | Giáo viên biết bài cần dạy nhưng mất thời gian nghĩ cấu trúc, hoạt động, câu hỏi dẫn dắt và bài tập phù hợp. | Cao |
| Bám đúng khung CV 5512 | Mục tiêu tách 3 phần, 4 hoạt động a/b/c/d, học liệu, đáp án, an toàn — nhiều mục chi tiết, dễ thiếu. | Rất cao |
| Chuyển giáo án thành học liệu | Cùng một nội dung phải biến thành phiếu học tập, quiz, đáp án. | Cao |
| Rà soát lỗi chuyên môn/an toàn | AI/tài liệu mạng có thể sai PTHH, sai đáp án, lệch mục tiêu, hoặc thí nghiệm thiếu lưu ý an toàn. | Rất cao |
| Tài liệu nguồn lạc môn/sai bài | Upload nhầm PDF không phải Hóa hoặc sai bài → giáo án sai hoàn toàn. | Cao |
| Theo đúng format mẫu chuẩn | Giáo án cần theo mẫu CV 5512; nếu sai format, giáo viên vẫn phải chỉnh nhiều. | Cao |

---

## 2. Mục tiêu, non-goals và giả định

### 2.1 Mục tiêu sản phẩm

- Giảm thời gian giáo viên Hóa học tạo bản nháp giáo án và học liệu cho một bài học.
- Tạo đầu ra có cấu trúc CV 5512, dễ chỉnh sửa, **có căn cứ (citation) từ SGK/tài liệu được cung cấp**.
- Giúp giáo viên kiểm soát chất lượng bằng checklist 13 tiêu chí, evidence và trạng thái phê duyệt.
- Đảm bảo an toàn chuyên môn: rà PTHH, cảnh báo bài thí nghiệm thiếu an toàn, chặn tài liệu nguồn lạc môn.
- Hỗ trợ chia sẻ/duyệt giáo án trong tổ chuyên môn.
- Đo được hiệu quả qua latency, checklist pass rate, chất lượng RAG (RAGAS), độ bền và chi phí thật.

### 2.2 Non-goals

- Không thay thế giáo viên hoặc tổ chuyên môn trong quyết định nội dung cuối cùng.
- Không cam kết output dùng ngay 100% mà không cần kiểm tra.
- Không hỗ trợ tất cả môn/lớp — bản cuối chốt Hóa học lớp 10.
- Không tự động thu thập dữ liệu học sinh cá nhân hoặc điểm số nhạy cảm.
- Không xây Agent tự chủ truy cập nhiều hệ thống trường học.
- Không tự động xuất bản giáo án final nếu giáo viên chưa duyệt.
- **Không làm tính năng sinh slide** (đã thử nghiệm rồi gỡ khỏi phạm vi).

### 2.3 Giả định

| Giả định | Mô tả |
|----------|-------|
| Đối tượng | Giáo viên THPT môn Hóa học **lớp 10**. |
| Đầu ra chính | Giáo án nháp theo CV 5512, phiếu học tập, 5-10 câu hỏi kiểm tra nhanh, đáp án/hướng dẫn chấm. |
| Nguồn dữ liệu | SGK Hóa 10 (3 bộ sách) do giáo viên cung cấp (PDF/ảnh/text), mẫu giáo án CV 5512, học liệu được phép sử dụng. |
| Cách triển khai | Web app có đăng nhập, form nhập ngữ cảnh, RAG persistent trên nguồn đã nạp, editor chỉnh theo module, export DOCX/PDF, Tổ chuyên môn, Admin. |
| Ranh giới AI | AI chỉ đề xuất; giáo viên duyệt từng phần trước khi export hoặc sử dụng trên lớp. |
| Auth/User Accounts | Bắt buộc. Mọi project, tài liệu nguồn, output và feedback gắn với user sở hữu và quyền truy cập. |

---

## 3. Người dùng, stakeholder và jobs-to-be-done

### 3.1 Persona chính

| Persona | Nỗi đau | Giá trị cần có |
|---------|---------|----------------|
| Giáo viên Hóa học mới | Thiếu kinh nghiệm thiết kế hoạt động; cần dàn ý, ví dụ, câu hỏi gợi mở và checklist giáo án. | Nhanh có bản nháp đúng cấu trúc CV 5512, dễ học từ mẫu. |
| Giáo viên Hóa học kinh nghiệm | Không thiếu chuyên môn nhưng thiếu thời gian; muốn biến ý tưởng thành học liệu nhanh hơn. | Sinh phiếu học tập, quiz, đáp án và chỉnh nhanh từng module. |
| Tổ trưởng chuyên môn | Cần chuẩn hóa chất lượng và chia sẻ tài nguyên dùng chung trong tổ. | Chia sẻ/duyệt/nhân bản giáo án nội bộ, checklist, citation nguồn. |
| Sinh viên sư phạm Hóa | Cần học cách xây dựng kế hoạch bài dạy chuẩn CV 5512. | Khung giáo án tham khảo, gợi ý học liệu/quiz, phản hồi checklist. |

### 3.2 Jobs-to-be-done

- Khi chuẩn bị một bài dạy Hóa học mới, giáo viên muốn nhập lớp/bộ sách/tên bài/số tiết và nạp SGK để nhận bản nháp giáo án đủ cấu trúc thay vì bắt đầu từ trang trắng.
- Khi cần học liệu đi kèm, giáo viên muốn hệ thống đề xuất và sinh phiếu học tập, quiz, đáp án theo từng hoạt động.
- Khi cần nộp giáo án hoặc chia sẻ tổ chuyên môn, giáo viên muốn output rõ ràng, có căn cứ, đúng format và dễ export.
- Khi rà soát, giáo viên muốn checklist chỉ ra phần thiếu/cần sửa kèm evidence và citation nguồn.
- Khi làm việc nhóm, tổ trưởng muốn duyệt/ghim/nhân bản giáo án và thảo luận nội bộ.

---

## 4. Workflow hiện tại và workflow sản phẩm

### 4.1 Current-state workflow

| Bước | Mô tả | Nút thắt |
|------|-------|----------|
| 1 | Đọc chương trình, kế hoạch dạy học và tài liệu nguồn | Tài liệu nằm nhiều nơi; khó chuyển nhanh thành mục tiêu/hoạt động cụ thể. |
| 2 | Xác định mục tiêu và cấu trúc tiết học | Cần cân bằng kiến thức, kỹ năng, hoạt động, thời lượng và năng lực lớp. |
| 3 | Tìm ví dụ, bài tập, hoạt động | Nguồn chất lượng không đồng đều; tốn thời gian chọn lọc. |
| 4 | Soạn giáo án và hoạt động | Bước tốn công nhất; cần năng lực sư phạm cao. |
| 5 | Tạo học liệu đi kèm | Phải tái biên soạn cùng một nội dung thành nhiều định dạng. |
| 6 | Chỉnh format theo mẫu CV 5512 | Phải chỉnh thủ công nhiều. |
| 7 | Rà soát, chỉnh sửa, dạy | Feedback sau lớp thường rời rạc, khó tái sử dụng. |

### 4.2 Workflow sản phẩm với EduDraft AI

Workflow **6 bước** giáo viên đi qua, với **sinh từng bước có duyệt** (bỏ one-shot). Nguyên tắc: chọn template → cấp nguồn SGK (OCR + kiểm nội dung) → LLM sinh khung → giáo viên duyệt & sinh học liệu theo hoạt động → rà soát (PTHH & an toàn) → export.

| Bước | AI/hệ thống làm gì | Giáo viên làm gì | Output |
|------|--------------------|------------------|--------|
| 1 | Hiển thị thư viện template CV 5512 | Chọn **template CV 5512** (hoặc dùng mặc định) | Khung giáo án được chọn. |
| 2 | Hiển thị form thông tin bài | Nhập **lớp 10, bộ sách (KNTT/CTST/Cánh diều), tên bài, số tiết** | Ngữ cảnh bài học. |
| 3 | **OCR SGK (Qwen vision / Azure)** + **kiểm nội dung sau OCR** (đúng môn Hóa? là bài nào?) + **tự nhận diện loại bài** | **Upload SGK (PDF/ảnh)** → rà text OCR → **xác nhận** loại bài; nếu tài liệu lạc môn thì bị chặn/cảnh báo | Nguồn SGK đã kiểm + loại bài đã xác nhận. |
| 4 | **Sinh khung giáo án** (streaming theo nấc) rồi **đề xuất học liệu theo từng hoạt động**, sinh học liệu đã chọn, **đồng bộ** vào giáo án; mỗi ô khung gắn **citation nguồn SGK** | Duyệt khung, chọn/duyệt học liệu từng hoạt động | Giáo án + học liệu (draft) có citation. |
| 5 | Hiển thị từng phần kèm **checklist 13 tiêu chí** (nhấn mạnh **PTHH** & **an toàn**) | **Xem, sửa tại chỗ hoặc sinh lại từng phần** (RTE); rà PTHH và an toàn | Giáo án + học liệu đã được giáo viên duyệt. |
| 6 | Render **file Word/PDF** (giáo án + học liệu), công thức hóa học hiển thị đúng | Tải file; (tùy chọn) chia sẻ vào Tổ chuyên môn | File .docx/.pdf hoàn chỉnh. |

> **Grounding:** RAG semantic **persistent per-project (pgvector)** — nguồn SGK được chunk + embed (DashScope v4) + truy xuất top-k đưa vào prompt; citation theo **từng ô khung** (Method B — truy hồi ngược đoạn SGK bám nhất). Hybrid retrieval + reranking + kho tái dùng nhiều tài liệu → hướng phát triển tiếp.

---

## 5. Phạm vi và yêu cầu chức năng

### 5.1 Scope

| Phạm vi | Nội dung |
|---------|----------|
| Đã ship (P0 — 6 bước cốt lõi) | Auth; chọn template CV 5512 (FR-16); form thông tin lớp/bộ sách/tên bài/số tiết (FR-01); upload SGK PDF/ảnh + vision OCR (FR-02); kiểm nội dung PDF + nhận diện loại bài (FR-18, FR-21); RAG semantic persistent + citation từng ô (FR-11, FR-11b); sinh khung + học liệu từng bước (FR-03/04/05); PTHH (FR-14); checklist 13 tiêu chí + safety gate (FR-06a/13); editor sửa tại chỗ (FR-07); export Word + PDF (FR-08). |
| Đã ship (vốn P1) | **Tổ chuyên môn** — chia sẻ/duyệt/nhân bản/thảo luận (FR-19); **Admin & AI Usage** — theo dõi cost/token/lỗi thật + feedback (FR-20); demo login + phân quyền user/admin_viewer. |
| Chưa làm / hướng tiếp | Rubric/template alignment chi tiết (FR-06b); gợi ý mô phỏng PhET/video (FR-17); kho RAG tái dùng nhiều tài liệu (persistent RAG mở rộng); phân hóa "sinh lại theo độ khó" per-item; RBAC đầy đủ (FR-12). |
| Out of scope | Agent tự chủ / web research mở; tích hợp LMS/SIS; phân tích điểm học sinh; hỗ trợ mọi môn/lớp; **tính năng sinh slide** (đã gỡ). |

### 5.2 Functional requirements

**Môn chốt: Hóa học THPT lớp 10.** Cột Trạng thái phản ánh code thực tế tại 2026-07-07 (✅ Done / ⚠️ Một phần / ❌ Chưa làm / 🗑️ Đã gỡ).

**Nền tảng — xuyên suốt mọi bước**

| ID | Tên | Ưu tiên | Trạng thái | Mô tả |
|----|-----|---------|-----------|-------|
| FR-00 | Auth & User Accounts | P0 | ✅ Done | Đăng nhập JWT (HttpOnly cookie) + Google login tùy chọn; mỗi project/tài liệu/output gắn owner. Demo login tự tạo acc thử. |
| FR-11 | Grounding nguồn (RAG semantic persistent) | P0 | ✅ Done | Chunk → embed (DashScope `text-embedding-v4`) → top-k qua **pgvector** (sống qua restart), cách ly theo `project_id`. Chroma tùy chọn. |
| FR-11b | Citation theo từng ô khung | P0 | ✅ Done | Mỗi ô a/b/c hiển thị tối đa N đoạn SGK bám nhất (Method B truy hồi ngược); LLM-judge chấm "Có căn cứ / Một phần / Lệch nguồn". |

**Bước 1 — Chọn template**

| ID | Tên | Ưu tiên | Trạng thái | Mô tả |
|----|-----|---------|-----------|-------|
| FR-16 | Thư viện mẫu giáo án (khung CV 5512) | P0 | ✅ Done | Khung mẫu CV 5512 (section bắt buộc) + few-shot exemplar khi gen (tách bạch "ví dụ tham khảo", không nhồi vào output). |

**Bước 2 — Form thông tin**

| ID | Tên | Ưu tiên | Trạng thái | Mô tả |
|----|-----|---------|-----------|-------|
| FR-01 | Tạo Lesson Project + form thông tin | P0 | ✅ Done | Khối lớp (10/11/12), **bộ sách (KNTT/CTST/Cánh diều)**, **tên bài** (combobox chọn/nhập), **số tiết**, mục tiêu, bối cảnh lớp. |

**Bước 3 — Nạp SGK + kiểm nội dung + nhận diện loại bài**

| ID | Tên | Ưu tiên | Trạng thái | Mô tả |
|----|-----|---------|-----------|-------|
| FR-02 | Input nguồn SGK: text + ảnh/PDF + OCR | P0 | ✅ Done | Dán text hoặc **upload ảnh/PDF SGK**; OCR **Qwen vision `qwen-vl-plus`** (bám prompt, xuất chỉ số dưới Unicode) + **Azure** fallback; trạng thái trích PDF bền qua điều hướng. |
| FR-18 | Tự nhận diện loại bài | P0 | ✅ Done | LLM đọc SGK phân loại (lý thuyết / có thí nghiệm) để giáo viên xác nhận; quyết định yêu cầu an toàn (liên kết FR-13). |
| FR-21 | Kiểm nội dung PDF sau OCR | P0 | ✅ Done | LLM kiểm "đúng môn Hóa? là bài nào?" — **verdict mềm** (cảnh báo để GV soi) + **chặn cứng** khi tài liệu chắc chắn không phải môn Hóa; degrade về keyword khi thiếu LLM. |

**Bước 4 — Sinh khung + học liệu (từng bước)**

| ID | Tên | Ưu tiên | Trạng thái | Mô tả |
|----|-----|---------|-----------|-------|
| FR-03 | Sinh giáo án (flow từng bước) | P0 | ✅ Done | Sinh **khung giáo án streaming theo nấc** rồi làm giàu chi tiết; điền vào template CV 5512 (mục tiêu 3 phần, tiến trình a/b/c/d, **PTHH**, **safety_notes**). One-shot đã gỡ. |
| FR-04 | Sinh học liệu | P0 | ✅ Done | **Đề xuất học liệu theo từng hoạt động** → sinh phiếu học tập, bài tập, 5-10 câu hỏi/quiz, đáp án → **đồng bộ** vào giáo án. |
| FR-05 | Phân hóa nội dung | P0 | ⚠️ Một phần | Biến thể mức cơ bản/chuẩn/nâng cao; "sinh lại theo độ khó" per-item → hướng tiếp. |
| FR-14 | Phương trình & công thức hóa học | P0 | ✅ Done | Sinh `chemical_equations`; render chỉ số dưới/trên, ion, mũi tên phản ứng đúng trên UI và DOCX. Quy ước **Unicode thuần, không LaTeX**. |

**Bước 5 — Review & duyệt (nhấn mạnh PTHH & an toàn)**

| ID | Tên | Ưu tiên | Trạng thái | Mô tả |
|----|-----|---------|-----------|-------|
| FR-06a | Quality checklist | P0 | ✅ Done | Checklist **13 tiêu chí rule-based** pass/warn/fail kèm evidence + gợi ý sửa; tự tính lại khi lưu; điều khiển vòng lặp regenerate. Danh sách: Phụ lục D. |
| FR-13 | Safety gate cho bài thí nghiệm | P0 | ✅ Done | Bài thí nghiệm thiếu `safety_notes` → checklist **FAIL**; cảnh báo dây chuyền trong editor. |
| FR-07 | Editor theo module | P0 | ✅ Done | Sửa **tại chỗ trên bản in** (RTE) từ bước Đồng bộ; sửa/sinh lại từng khối, lưu → checklist tự tính lại; xem citation nguồn; re-sync thông minh. |

**Bước 6 — Export**

| ID | Tên | Ưu tiên | Trạng thái | Mô tả |
|----|-----|---------|-----------|-------|
| FR-08 | Export Word/PDF | P0 | ✅ Done | Xuất **DOCX + PDF** (giáo án + học liệu), công thức hóa học đúng chỉ số dưới (vd H₂SO₄). Preview DOCX trực tiếp trong editor (HTML mirror của build_docx). |

**Cộng tác & vận hành (đã ship)**

| ID | Tên | Ưu tiên | Trạng thái | Mô tả |
|----|-----|---------|-----------|-------|
| FR-19 | Tổ chuyên môn | P1 | ✅ Done | Tạo/vào tổ bằng **mã mời** (tổ trưởng duyệt); **chia sẻ, duyệt/ghim, thảo luận, nhân bản** giáo án nội bộ. |
| FR-20 | Admin & AI Usage | P1 | ✅ Done | Admin chính (toàn quyền) + admin phụ (chỉ xem); theo dõi **cost/token/lỗi LLM thật** (`usage_events`), phân trang server, nhận & trả lời feedback. |

**Hướng phát triển (chưa làm)**

| ID | Tên | Ưu tiên | Trạng thái | Mô tả |
|----|-----|---------|-----------|-------|
| FR-06b | Rubric/template alignment | P1 | ❌ Chưa làm | Upload rubric/mẫu chuẩn → trích tiêu chí + format similarity breakdown (xem Ch.5.4). |
| FR-17 | Gợi ý mô phỏng & video | P1 | ❌ Chưa làm | Map chủ đề Hóa → link PhET + gợi ý từ khóa video. |
| FR-12 | Phân quyền theo vai trò (RBAC đầy đủ) | P1 | ⚠️ Một phần | Đã có user / admin / admin_viewer; vai trò tổ trưởng/tổ viên trong FR-19. Mở rộng RBAC cấp trường → hướng tiếp. |
| FR-10 | Library kho tài nguyên | P1 | ❌ Chưa làm | Kho RAG tái dùng nhiều tài liệu (SGK dùng chung), tìm lại theo lớp/bài. |
| — | Slide Studio | — | 🗑️ Đã gỡ | Dựng thử (sinh slide HTML) rồi gỡ khỏi sản phẩm (`FEATURE_SLIDES=false`). |

### 5.3 User stories và acceptance criteria chính

User stories theo **6 bước workflow** (Ch.4.2).

| ID | Bước | User story | Acceptance criteria | Related FRs |
|----|------|-----------|---------------------|-------------|
| US-00 | Nền tảng | Là giáo viên, tôi muốn đăng nhập để quản lý lesson projects và tài liệu của mình. | Đăng nhập/đăng xuất được; chỉ thấy project/tài liệu mình có quyền; mọi output gắn owner + timestamp. | FR-00, NFR-01 |
| US-01 | 1-2 | Là giáo viên, tôi muốn chọn khung CV 5512 và nhập thông tin bài (lớp 10, bộ sách, tên bài, số tiết). | Chọn template; form thu đủ trường + validate; tên bài combobox chọn/nhập. | FR-16, FR-01 |
| US-02 | 3 | Là giáo viên, tôi muốn upload SGK (PDF/ảnh) và để AI OCR + kiểm nội dung + nhận diện loại bài. | OCR ra text để rà; **chặn/cảnh báo tài liệu lạc môn**; AI đề xuất loại bài; giáo viên xác nhận. | FR-02, FR-18, FR-21 |
| US-03 | 4 | Là giáo viên, tôi muốn AI sinh khung giáo án rồi đề xuất/sinh học liệu theo từng hoạt động, có citation nguồn. | Khung streaming theo nấc; đề xuất học liệu per-hoạt-động; mỗi ô khung có citation SGK; trạng thái draft. | FR-03, FR-04, FR-05, FR-14, FR-11, FR-11b |
| US-04 | 5 | Là giáo viên, tôi muốn xem/sửa tại chỗ/sinh lại từng phần, đặc biệt rà PTHH và an toàn. | Checklist 13 tiêu chí + evidence; sửa RTE trên bản in; bài thí nghiệm thiếu an toàn → cảnh báo fail; checklist tự tính lại. | FR-06a, FR-07, FR-13, FR-14 |
| US-05 | 6 | Là giáo viên, tôi muốn xuất Word/PDF gồm giáo án + học liệu để nộp/chia sẻ. | DOCX/PDF giữ format rõ, công thức hóa học hiển thị đúng (vd H₂SO₄); preview trước khi xuất. | FR-08 |
| US-06 | Cộng tác | Là tổ trưởng, tôi muốn chia sẻ/duyệt/nhân bản giáo án trong tổ chuyên môn. | Tạo/vào tổ bằng mã mời (tổ trưởng duyệt); chia sẻ, ghim, thảo luận, nhân bản bài trong tổ. | FR-19 |
| US-07 | Vận hành | Là admin, tôi muốn theo dõi chi phí/độ ổn định LLM và phản hồi người dùng. | Xem cost/token/lỗi thật theo user; phân trang; nhận & trả lời feedback. | FR-20 |

### 5.4 FR-06b: Rubric/template alignment (hướng tiếp)

Khi giáo viên upload mẫu giáo án chuẩn hoặc rubric, hệ thống cần: (1) trích tiêu chí + cấu trúc từ mẫu; (2) so sánh giáo án AI với các tiêu chí; (3) chỉ ra đạt/chưa đạt/cần xem lại; (4) đưa evidence (đoạn trong output + section mẫu); (5) tính **format similarity theo từng nhóm** (heading, thứ tự section, trường bắt buộc, bảng hoạt động, đánh giá, học liệu) thay vì một con số tổng. Đây là hướng phát triển; review ở bản cuối dùng checklist FR-06a.

---

## 6. Yêu cầu AI/RAG, dữ liệu và an toàn

### 6.1 Kiến trúc AI mức cao

EduDraft AI là **workflow có kiểm soát**, không phải chatbot tự do:

`Auth/User Context → Chọn khung CV 5512 → Nạp SGK (OCR + kiểm nội dung) → RAG semantic retrieve top-k (pgvector) → Sinh khung giáo án (streaming) → Đề xuất/sinh học liệu per-hoạt-động → Đồng bộ + citation từng ô → Checklist 13 tiêu chí + safety gate → Teacher review/sửa RTE → Export DOCX/PDF → (tùy chọn) chia sẻ Tổ chuyên môn → Logging usage_events.`

| Thành phần | Vai trò | Yêu cầu kiểm soát |
|------------|---------|-------------------|
| Auth/User Accounts | Xác định user, role, quyền truy cập. | Bắt buộc mọi P0 flow; không truy cập ngoài quyền. |
| Vision/OCR | Trích text từ ảnh/PDF SGK (Qwen vision + Azure). | Giáo viên rà text; **kiểm nội dung lạc môn (FR-21)** trước khi gen. |
| LLM generation | Sinh khung giáo án, học liệu, quiz, đáp án. | Prompt có schema; few-shot từ mẫu chuẩn; không tự bịa nguồn; công thức Unicode thuần. |
| RAG (pgvector) | Truy xuất nguồn SGK theo `project_id`; citation từng ô. | Cách ly project; citation Method B; LLM-judge chấm căn cứ. |
| Quality checker | Checklist 13 tiêu chí (rule) + LLM-judge chấm mềm (review_flags). | Pass/warn/fail; fail an toàn → chặn; judge chạy temperature ≈ 0. |
| Rate limiter | Chống 429/503 free tier. | **Per-model** (trần DashScope theo từng model) + timeout slot fail-open. |
| Human-in-the-loop | Giáo viên chỉnh, duyệt, quyết định bản cuối. | Không có nút tự động xuất bản không qua duyệt. |
| Guardrail đầu ra | Quét rò rỉ khóa/PII trước khi trả. | Chặn 100% api_key + email trong test (xem `eval/`). |
| Logging/Observability | LangSmith tracing + Custom Log `usage_events`. | Ghi model/prompt version, token, cost thật (giá Qwen), lỗi; không lưu dữ liệu học sinh cá nhân. |

**Stack thực tế (khớp code repo tại 2026-07-07):**

| Lớp | Công nghệ |
|-----|-----------|
| AI Agent / workflow | LangGraph + LangChain (validate → retrieve → core → materials → quiz → merge → checklist → regen) |
| LLM | **Alibaba Qwen `qwen3-max`** qua DashScope (OpenAI-compatible); `qwq-plus` cho cổng gác review; `qwen-turbo`/`qwen-flash` cho evaluate/classify; **mock fallback** khi thiếu key. |
| OCR / Vision | **Qwen `qwen-vl-plus`** (chính) + **Azure Document Intelligence** (fallback) |
| Embedding | **DashScope `text-embedding-v4`** (mặc định, 1024-dim, free 1M) · Voyage `voyage-4` (tùy chọn) |
| RAG vector store | **pgvector (Postgres)** persistent per-project · Chroma (đĩa local) tùy chọn |
| Backend | FastAPI + Uvicorn, SQLAlchemy 2.0, Python 3.11+ |
| Database | PostgreSQL + pgvector (dev & prod) · SQLite (test/fallback) |
| Frontend | React + Vite |
| Export | python-docx (công thức Hóa subscript đúng) + PDF |
| Observability | LangSmith (tracing) + Custom Log `usage_events` (nguồn cost chính, giá Qwen thật) |
| Deploy | Vercel (FE) + Render (BE) + Supabase (DB); self-ping + GitHub Actions keep-alive |

### 6.2 RAG pipeline

| Bước | Tên | Mô tả | Output |
|------|-----|-------|--------|
| 1 | Document ingestion | Nhận SGK Hóa 10 (PDF/ảnh/text) gắn owner + `project_id`. | Raw documents. |
| 2 | OCR + kiểm nội dung | Qwen vision/Azure trích text; LLM kiểm đúng môn/bài (FR-21). | Text đã rà + verdict. |
| 3 | Chunking | Chia theo cấu trúc (`RAG_CHUNK_SIZE=800`, overlap 120); lọc rác OCR (bảng `<td>`, ký tự vụn), nhận diện warm-up. | Chunks có metadata. |
| 4 | Embedding & indexing | Embed DashScope v4 → index pgvector per-project. | Vector index persistent. |
| 5 | Retrieval | Top-k (`RAG_TOP_K=4`) theo `project_id` (cách ly). | Candidate passages. |
| 6 | Generation grounding | LLM sinh khung/học liệu theo schema, bám nguồn truy xuất. | Draft có nguồn. |
| 7 | Citation từng ô (Method B) | Mỗi ô a/b/c truy hồi ngược top đoạn SGK bám nhất (≥ ngưỡng) + LLM-judge chấm căn cứ. | Citation + badge Có căn cứ/Một phần/Lệch nguồn. |
| 8 | Quality checking | Checklist 13 tiêu chí + evidence + safety gate. | Review panel. |

### 6.3 Dữ liệu cần có

| Nhóm | Chi tiết |
|--------------|----------|
| Must-have | SGK Hóa 10 do giáo viên cung cấp; mẫu giáo án CV 5512; metadata quyền truy cập + `project_id`. |
| Nice-to-have | Kho SGK dùng chung (persistent RAG mở rộng), lịch sử chỉnh sửa, feedback sau lớp. |
| Not needed | Điểm số cá nhân học sinh, hồ sơ nhạy cảm, tích hợp LMS/SIS, agent tự truy cập hệ thống trường. |

### 6.4 Non-functional requirements

| ID | Nhóm | Yêu cầu | Kết quả thật |
|----|------|---------|--------------|
| NFR-01 | Bảo mật | Auth bắt buộc; phân quyền user/tổ; guardrail đầu ra quét rò rỉ khóa/PII. | Privacy block 100% (test). |
| NFR-02 | Độ tin cậy | Output luôn trạng thái draft; cảnh báo khi thiếu nguồn/lệch/độ tự tin thấp; fallback trung thực (không mock thầm lặng ở prod). | Availability 100% khi fallback; success 100% (20/20). |
| NFR-03 | Hiệu năng | Sinh **cả bộ** giáo án (nhiều LLM call) — target p50 < 45s. | p50 **44.7s** (avg 59.9s, p95 115.6s do Qwen free-tier RPM). |
| NFR-04 | Khả dụng | Form đơn giản, không cần viết prompt dài; onboarding coach-mark. | ✅ |
| NFR-05 | Truy vết | Mỗi output có citation nguồn, checklist evidence, model/prompt, thời điểm, người tạo/duyệt. | ✅ (usage_events + citation) |
| NFR-06 | Chi phí | Theo dõi token/cost per lesson (giá Qwen thật); giới hạn retry; rate limit per-model. | ~$0.0378/giáo án (đo thật). |

---

## 7. Metrics, evaluation và kết quả đo thật

> Bằng chứng chi tiết: [`eval/results/`](../../eval/results/) — `report.md`, `eval_metrics_report.md`, `cost_report.md`, `guardrails.md`, `retrieval_eval_report.md`; harness độ bền `eval/chaos_eval/`; RAGAS `eval/ragas/`.

### 7.1 Kết quả đo (2026-06-27, baseline 20 lượt one-shot, Qwen thật, mock 0%)

| Nhóm | Metric | Target | **Actual** |
|------|--------|--------|-----------|
| Vận hành | Latency p50 / avg / p95 | p50 < 45s | **44.7s** / 59.9s / 115.6s |
| Vận hành | Success rate | ≥ 95% | **100%** (20/20) |
| Vận hành | Cost / generation (giá Qwen thật) | < $0.03 | **$0.0378** |
| Vận hành | Mock rate | < 5% | **0%** |
| Chất lượng | Checklist pass rate (13 tiêu chí) | ≥ 80% | **98.5%** |
| Chất lượng | RAG retrieval — knowledge hit / rò rỉ chéo | ≥ 3/3 · 0 | **3/3 · 0** (cosine 0.58–0.71) |
| Chất lượng | RAGAS Faithfulness / Answer Relevance | > 0.70 | **0.86 / 0.90** |
| Chất lượng | RAGAS Context Precision / Recall | > 0.60 | **0.86 / 0.83** |
| Độ bền | Availability khi fallback (chaos harness) | ≥ 99% | **100%** (ngăn 14 lỗi 500) |
| An toàn | Privacy block rate | 100% | **100%** (bắt api_key + email) |
| Test | Coverage (pytest) | > 60% | **85%** (288 passed, 5 skipped) |

### 7.2 Eval plan

| Hạng mục | Cách thực hiện |
|----------|----------------|
| Metrics tự động | `eval/eval_metrics.py` (latency/success/cost/checklist), `eval/eval_retrieval.py` (retrieval RAG thật), `eval/ragas_eval.py` (4 chỉ số RAGAS, LLM-judge temp=0). |
| Độ bền | `eval/chaos_eval/` — mô phỏng cache→primary→backup→catch, so sánh CÓ/KHÔNG catch + privacy guard (offline, no Redis). |
| Integration/UAT | 5 test case thủ công (happy path · lỗi PDF/OCR · mock fallback · phân loại loại bài · export DOCX) — `eval/EVAL_EVIDENCES.md` + screenshots. |
| Human evaluation | Beta 5-10 giáo viên Hóa chấm output + thu rating (đang tiến hành). |
| HITL thresholds | Thiếu nguồn, sai PTHH/đáp án, bài thí nghiệm thiếu an toàn, tài liệu lạc môn → cảnh báo/chặn export/cần duyệt kỹ. |

### 7.3 Tiêu chí nghiệm thu (đạt)

- **(Nền tảng)** Đăng nhập, tạo lesson project, quản lý theo quyền. ✅
- **(Bước 1-2)** Chọn template CV 5512; form thu đủ lớp 10/bộ sách/tên bài/số tiết. ✅
- **(Bước 3)** Upload SGK PDF/ảnh; OCR + **kiểm nội dung lạc môn**; nhận diện loại bài; giáo viên xác nhận. ✅
- **(Bước 4)** Sinh khung + học liệu từng bước; citation nguồn từng ô; bám SGK. ✅
- **(Bước 5)** Sửa/sinh lại theo module (RTE); checklist + evidence; bài thí nghiệm thiếu an toàn bị cảnh báo; PTHH rà được. ✅
- **(Bước 6)** Export Word/PDF không lỗi format nghiêm trọng, công thức hóa học đúng. ✅
- **(Cộng tác/Vận hành)** Tổ chuyên môn + Admin/AI Usage hoạt động. ✅
- Đo được latency/checklist/RAGAS/coverage/availability/cost thật. ✅
- **(Đang làm)** Thu rating giáo viên ≥ 4/5 ở beta.

---

## 8. Rủi ro, rollout và câu hỏi mở

### 8.1 Rủi ro và mitigation

| Rủi ro | Tác động | Giảm thiểu |
|--------|----------|------------|
| AI sai kiến thức/đáp án/PTHH | Học sinh hiểu sai, mất niềm tin | RAG nguồn SGK + citation từng ô, checklist, teacher approval, LLM-judge. |
| Tài liệu nguồn lạc môn/sai bài | Giáo án sai hoàn toàn | **FR-21** kiểm nội dung sau OCR (chặn cứng khi chắc chắn lạc môn). |
| Bài thí nghiệm thiếu an toàn | Rủi ro an toàn | Safety gate: thiếu `safety_notes` → checklist FAIL + cảnh báo. |
| 429/503 free tier (Qwen RPM, Render sleep) | Lỗi/treo khi nhiều user | Rate limiter **per-model** + Retry-After + timeout slot; self-ping + keep-alive; p95 cao do đây. |
| Rò rỉ khóa/PII ra output | Rủi ro bảo mật | Guardrail đầu ra quét rò rỉ (block 100% trong test). |
| Chi phí LLM vượt mốc | Tốn kém | Định tuyến model theo tác vụ (turbo/flash cho việc nhẹ), theo dõi `usage_events`. |
| Adoption thấp | Công cụ mạnh nhưng không vào workflow thật | UX form đơn giản, editor sửa tại chỗ, export quen thuộc, Tổ chuyên môn, pilot beta. |

### 8.2 Rollout plan

| Giai đoạn | Deliverable | Trạng thái |
|-----------|-------------|-----------|
| GĐ 0 — Nền lõi | Auth, RAG semantic, generator giáo án + học liệu, checklist 13 tiêu chí, export DOCX, mock fallback. | ✅ Xong |
| GĐ 1 — Hoàn thiện 6 bước | Template CV 5512 (FR-16); upload ảnh/PDF + vision OCR (FR-02); kiểm nội dung + nhận diện loại bài (FR-18/21); form đủ trường (FR-01); flow từng bước (FR-03); safety gate (FR-13); citation từng ô (FR-11b). | ✅ Xong |
| GĐ 2 — Cộng tác & vận hành | Tổ chuyên môn (FR-19); Admin & AI Usage (FR-20); RAG persistent pgvector; rate limiter per-model; export PDF. | ✅ Xong |
| GĐ 3 — Eval & Deploy | Đo thật (latency/checklist/RAGAS/chaos/coverage); deploy Vercel + Render + Supabase; keep-alive; bộ evidence `eval/results/`. | ✅ Xong |
| GĐ 4 — Beta & Decision | Beta 5-10 giáo viên Hóa; thu rating/feedback; Go/mở rộng lớp-môn; cân nhắc P1 còn lại (FR-06b, FR-17, kho RAG dùng chung). | 🔄 Đang làm |

### 8.3 Go / Not Yet / No-Go

| Quyết định | Điều kiện |
|------------|-------------------|
| **Go (đã chọn)** | Bài toán rõ, pain point lặp lại, AI có lợi thế với tác vụ soạn học liệu, kiểm soát được bằng workflow + RAG evidence + giáo viên duyệt; đã ship + deploy + có bằng chứng eval. |
| Not Yet | Nếu chưa có tài liệu nguồn hợp lệ / chưa có giáo viên tham gia eval. |
| No-Go | Nếu template phi AI đã đủ tốt, AI không tiết kiệm thời gian rõ ràng, hoặc lỗi chuyên môn vượt ngưỡng. |

### 8.4 Câu hỏi mở

**Đã chốt (bản cuối):** môn = **Hóa học THPT lớp 10**; workflow = 6 bước **soạn từng bước có duyệt**; grounding = RAG semantic **persistent pgvector** + citation từng ô; LLM = **Qwen/DashScope**; export = **DOCX + PDF**; input = ảnh/PDF/text SGK; đã bổ sung Tổ chuyên môn + Admin; **bỏ tính năng slide**.

**Còn mở (hướng tiếp):**
- Kho SGK dùng chung (persistent RAG mở rộng, tái dùng nhiều tài liệu) — bản quyền 3 bộ sách.
- Kéo latency p95 < 45s (lên gói Qwen trả phí / giảm retry 429).
- Đưa cost < $0.03/gen (định tuyến học liệu sang model rẻ hơn + nén prompt).
- Bật FR-06b (rubric/template alignment) và FR-17 (PhET/video) khi có nhu cầu.
- Thu đủ user rating ≥ 4/5 ở beta để chốt mở rộng lớp/môn.

---

## Phụ lục A — Problem Statement 9 trường

| Trường | Nội dung |
|--------|----------|
| Actor | Giáo viên phổ thông, **giáo viên THPT môn Hóa học lớp 10** là primary. |
| Workflow | Đọc chương trình/tài liệu → xác định mục tiêu → tìm nguồn → soạn giáo án → tạo học liệu → rà soát/dạy/chỉnh sửa. |
| Bottleneck | Chuyển mục tiêu bài học thành giáo án/học liệu cụ thể, đúng khung CV 5512 và khả thi trong lớp. |
| Impact | Tốn thời gian ngoài giờ, chất lượng học liệu không đồng đều, khó chuẩn hóa format, ít thời gian phản hồi học sinh. |
| Success Metric | Time saved, teacher acceptance rate, checklist pass rate, critical error rate, weekly active teachers. |
| Boundary | AI không tự xuất bản nội dung cuối, không thay giáo viên chấm/duyệt, không xử lý dữ liệu học sinh nhạy cảm. |
| AI Entry Point | Sau khi đăng nhập, nhập thông tin bài + nạp SGK; AI OCR/kiểm nội dung, sinh nháp, kiểm tra, gắn citation. |
| Solution Level | Workflow + LLM (vision) + RAG persistent; không dùng Agent tự chủ. |
| Risk & HITL | Sai kiến thức/PTHH/an toàn/lạc môn → checker cảnh báo/chặn, giáo viên duyệt; output luôn draft trước export. |

## Phụ lục B — Cấu trúc giao diện

| Màn hình | Bước WF | Chức năng |
|----------|---------|-----------|
| Login / Account | — | Đăng nhập/đăng xuất (JWT + Google tùy chọn), demo login, xác định vai trò & quyền. |
| Landing | — | Giới thiệu sản phẩm + video demo + CTA đăng ký. |
| Dashboard | — | Danh sách lesson projects, trạng thái draft/approved/exported, filter theo lớp/bài. |
| LessonForm (Template + thông tin + SGK) | 1-3 | Chọn template CV 5512; form lớp 10/bộ sách/tên bài/số tiết; upload SGK PDF/ảnh → OCR + **kiểm nội dung** + xác nhận loại bài. |
| Editor (khung + học liệu) | 4-5 | Sinh khung streaming; đề xuất/duyệt học liệu per-hoạt-động; sửa **tại chỗ (RTE)**; citation từng ô; checklist 13 tiêu chí; preview DOCX. |
| Export | 6 | Xuất **Word/PDF**, công thức hóa học đúng. |
| Tổ chuyên môn | Cộng tác | Tạo/vào tổ bằng mã mời; chia sẻ/duyệt/ghim/thảo luận/nhân bản giáo án. |
| Admin / AI Usage | Vận hành | Theo dõi cost/token/lỗi LLM thật, quản lý user (phân trang), feedback. |

## Phụ lục C — Glossary

| Thuật ngữ | Định nghĩa |
|-----------|------------|
| Học liệu | Tài nguyên phục vụ tiết học: phiếu học tập, quiz, câu hỏi kiểm tra nhanh, đáp án, handout. |
| Giáo án | Kế hoạch dạy học cho một tiết/bài theo CV 5512: mục tiêu, tiến trình, hoạt động GV-HS, thời lượng, học liệu, đánh giá. |
| Module | Một khối chỉnh sửa độc lập trong bản nháp (mục tiêu, khởi động, hoạt động, quiz…). |
| Alignment | Mức độ output bám mục tiêu, khung CV 5512 và nguồn SGK. |
| Evidence | Bằng chứng cho một checklist item: đoạn trong output, đoạn nguồn hoặc lý do cảnh báo. |
| Citation (từng ô) | Đoạn SGK bám nhất cho từng ô khung a/b/c (Method B truy hồi ngược) + badge căn cứ. |
| RAG | Retrieval-Augmented Generation: truy xuất nguồn liên quan trước khi LLM sinh nội dung. |
| pgvector | Extension vector của Postgres — lưu embedding RAG, sống qua restart. |
| Time-to-first-draft | Thời gian từ submit đến khi hiển thị bản nháp đầu tiên. |
| Draft/Approved | Draft = nội dung AI chưa duyệt; Approved = đã được giáo viên xác nhận. |
| CV 5512 | Công văn 5512/BGDĐT-GDTrH — khung cấu trúc kế hoạch bài dạy (giáo án) dùng làm mẫu chuẩn. |
| OCR / Vision LLM | Trích text từ ảnh/PDF SGK bằng LLM đọc ảnh (Qwen vision + Azure); giáo viên duyệt lại text. |
| Kiểm nội dung PDF | Bước LLM kiểm tài liệu sau OCR có đúng môn Hóa / đúng bài không (FR-21). |
| Safety gate | Cơ chế: bài có thí nghiệm mà thiếu ghi chú an toàn → checklist fail bắt buộc. |
| Tổ chuyên môn | Nhóm nội bộ để chia sẻ/duyệt/nhân bản/thảo luận giáo án. |
| usage_events | Custom Log ghi cost/token/lỗi mỗi lần gọi LLM (nguồn cost thật, giá Qwen). |

## Phụ lục D — 13 tiêu chí Quality Checklist (FR-06a, môn Hóa)

Rule-based, mỗi tiêu chí trả pass/warn/fail + evidence + gợi ý sửa. Cột "Nhóm" cho biết module nào được regenerate khi tiêu chí còn fail sửa được.

| # | Key | Tiêu chí | Nhóm |
|---|-----|----------|------|
| 1 | objectives | Có lesson objectives | core |
| 2 | warmup | Có warm-up / hoạt động mở bài | core |
| 3 | key_concepts | Có key concepts / kiến thức trọng tâm | core |
| 4 | equations | Có phương trình/công thức cần dùng (nếu bài yêu cầu) | core |
| 5 | main_activities | Có main activities (≥ 3 bước tiến trình) | core |
| 6 | teacher_student | Mỗi bước có hoạt động GV và HS | core |
| 7 | experiment | Có thí nghiệm/mô phỏng/quan sát phù hợp (nếu bài thực hành) | core |
| 8 | safety | Có safety notes khi bài có thí nghiệm/hóa chất — **fail = chặn** | core |
| 9 | assessment | Có assessment/quiz (5-10 câu) | quiz |
| 10 | answer_key | Có answer key phủ hết câu hỏi | quiz |
| 11 | differentiation | Có phân hóa basic/standard/advanced | core |
| 12 | homework | Có homework | materials |
| 13 | duration | Tổng thời lượng các bước ≈ thời lượng mục tiêu (±5') | core |

---

## Kết luận

EduDraft AI được triển khai như một **workflow product có kiểm soát**, tập trung vào bản nháp giáo án Hóa học THPT lớp 10 chất lượng, **có nguồn (citation), bám khung CV 5512, có checklist evidence và an toàn thí nghiệm**. Điểm khác biệt cốt lõi không phải chỉ là sinh nội dung nhanh, mà là sinh nội dung có căn cứ, kiểm soát được rủi ro chuyên môn, đo được hiệu quả thật (latency, checklist, RAGAS, chi phí) và hỗ trợ cộng tác trong tổ chuyên môn — trong quy trình soạn bài thật của giáo viên.
