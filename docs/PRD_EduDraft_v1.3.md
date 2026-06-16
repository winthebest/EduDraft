# EduDraft AI — Product Requirements Document

**AI Trợ Lý Soạn Giáo Án & Học Liệu Cho Giáo Viên Phổ Thông**

| Mục | Thông tin |
|-----|-----------|
| Phiên bản | v1.3 — Chốt môn Hóa học; chốt workflow 6 bước (template → SGK → auto nhận diện loại bài → gen giáo án + học liệu → review PTHH/an toàn → export Word) |
| Ngày | 2026-06-14 |
| Trạng thái | Draft for MVP planning |
| Phạm vi MVP | THCS — môn thí điểm: **Hóa học** |
| Đầu ra chính | Giáo án đã điền đầy đủ theo khung CV 5512 / template trường (1+ tiết) + học liệu (phiếu học tập, bài tập, câu hỏi/quiz, đáp án), có rà phương trình hóa học (PTHH) & an toàn, export Word |
| Mức giải pháp | Workflow + LLM (có vision) + RAG + Human-in-the-loop |
| Quyết định sản phẩm | Go cho MVP hẹp; không làm Agent tự chủ trong giai đoạn đầu (web research mở để P2) |

> **Cập nhật chính v1.3 (so với v1.2):**
> - Chốt môn MVP là **Hóa học THCS** (thay cho phương án môn ngoại ngữ ở v1.2).
> - **Chốt workflow 6 bước** (Ch.4.2): chọn template (CV 5512 / template trường) → form thông tin (lớp, **bộ sách**, tên bài, số tiết) → upload SGK (PDF/ảnh) → **LLM tự nhận diện loại bài (có thí nghiệm hay không) + user xác nhận** → sinh giáo án đã điền đầy đủ **kèm học liệu** → review (đặc biệt **rà PTHH & an toàn**) → export Word.
> - Thêm trường **bộ sách** (Kết nối tri thức / Chân trời sáng tạo / Cánh diều) và **số tiết** vào form tạo bài (FR-01); thêm **FR-18 tự nhận diện loại bài có thí nghiệm + xác nhận**.
> - Grounding: **RAG semantic (ChromaDB) đã có sẵn trong code và giữ nguyên cho MVP** (FR-11) — không downgrade về context stuffing; hybrid/rerank/thư viện nhiều tài liệu để P1.
> - Thêm **thư viện mẫu giáo án khung CV 5512** (khung rỗng + 1–2 few-shot exemplar) — FR-16.
> - Thêm **gợi ý mô phỏng/video**: MVP map chủ đề → link PhET + gợi ý từ khóa; YouTube whitelist (P1); web research mở (P2) — FR-17.
> - Tách quality thành **FR-06a checklist 13 tiêu chí (rule-based, đã có)** và **FR-06b evaluate rubric lai rule + LLM**.
> - Đồng bộ stack thực tế ở Ch.6: OpenAI-compatible LLM (gpt-4o-mini, cần bản vision cho ảnh), ChromaDB, SQLite/Postgres, React + Vite.
> - Bảng FR thêm cột **Trạng thái** phản ánh code thật; thêm Phụ lục D (13 tiêu chí checklist).

## Mục lục

1. Bối cảnh và vấn đề cần giải quyết
2. Mục tiêu, non-goals và giả định MVP
3. Người dùng, stakeholder và jobs-to-be-done
4. Workflow hiện tại và workflow tương lai
5. Phạm vi MVP và yêu cầu chức năng
6. Yêu cầu AI/RAG, dữ liệu và an toàn
7. Metrics, evaluation plan và tiêu chí nghiệm thu
8. Rủi ro, rollout plan và câu hỏi mở
- Phụ lục A — Problem Statement 9 trường
- Phụ lục B — Gợi ý cấu trúc giao diện MVP
- Phụ lục C — Glossary
- Phụ lục D — 13 tiêu chí Quality Checklist

---

## Tóm tắt định vị

EduDraft AI là web app dạng **Workflow + LLM (có vision) + RAG + Human-in-the-loop** giúp **giáo viên Hóa học THCS** tạo bản nháp giáo án 45 phút (theo khung CV 5512), học liệu (worksheet, câu hỏi kiểm tra nhanh, đáp án, slide outline) và gợi ý mô phỏng/video từ ảnh SGK, mục tiêu bài học và mẫu giáo án chuẩn. Quy trình ba bước: **(1) soạn giáo án** từ khung mẫu + ảnh SGK; **(2) sinh học liệu** kèm gợi ý mô phỏng PhET/video; **(3) evaluate** theo rubric/tiêu chí để giáo viên xem. Giáo viên luôn giữ quyền kiểm soát: AI chỉ tạo nháp, gợi ý, kiểm tra và chỉ ra evidence; giáo viên duyệt nội dung cuối cùng trước khi export hoặc sử dụng trên lớp.

---

## 1. Bối cảnh và vấn đề cần giải quyết

Giáo viên phổ thông phải chuyển chương trình, mục tiêu bài học và tài liệu nguồn thành giáo án, hoạt động lớp học và nhiều loại học liệu khác nhau. Công việc này lặp lại hàng tuần, diễn ra nhiều ngoài giờ, nhưng vẫn cần tùy biến theo môn học, lớp học, trình độ học sinh, thời lượng và bối cảnh thiết bị lớp học.

Trong MVP, nhóm quyết định thu hẹp phạm vi vào **môn Hóa học cấp THCS** để kiểm soát chất lượng nguồn dữ liệu, rubric, template giáo án và quy trình đánh giá. Môn Hóa có đặc thù riêng: nhiều **công thức/phương trình phản ứng**, có **thí nghiệm/hóa chất** đòi hỏi lưu ý an toàn, và nhiều nội dung phù hợp với **mô phỏng** (PhET) — đây vừa là thách thức vừa là điểm khác biệt của sản phẩm.

> **PROBLEM STATEMENT** — Giáo viên THCS môn Hóa học mất nhiều thời gian ngoài giờ để chuyển mục tiêu bài học, tài liệu nguồn (SGK) và mẫu giáo án chuẩn thành giáo án, học liệu, câu hỏi và hoạt động lớp học phù hợp; quy trình này lặp lại thường xuyên, yêu cầu cá nhân hóa cao theo trình độ lớp, đảm bảo an toàn thí nghiệm và đúng công thức hóa học, và cần giáo viên kiểm soát chặt chẽ chất lượng chuyên môn, format và tính khả thi trên lớp.

### 1.1 Quick Problem Card

| Trường | Nội dung PRD |
|--------|--------------|
| Problem | Giáo viên mất nhiều thời gian để soạn giáo án, học liệu, câu hỏi và hoạt động lớp học từ mục tiêu/chương trình; output cần bám chuẩn, phù hợp trình độ học sinh, đúng format mẫu giáo án và dễ chỉnh sửa. |
| Actor | Giáo viên THCS môn Hóa học là primary user. Stakeholder phụ gồm tổ trưởng chuyên môn, ban giám hiệu, học sinh, phụ huynh và bộ phận học vụ/chuyên môn. |
| Current workflow | Đọc chương trình/tài liệu → xác định mục tiêu → tìm tài liệu tham khảo → soạn giáo án/hoạt động → tạo học liệu → rà soát, chỉnh sửa và dạy. |
| Bottleneck | Chuyển đổi mục tiêu/chương trình thành giáo án, hoạt động, học liệu cụ thể, đa dạng, phân hóa và khả thi trong lớp học thật. |
| Impact | Quá tải ngoài giờ, chất lượng học liệu không đồng đều, khó phân hóa, khó theo đúng mẫu giáo án/tổ chuyên môn, ít thời gian phản hồi cá nhân cho học sinh. |
| Success metric | Giảm thời gian tạo bản nháp; tăng tỷ lệ nội dung được giữ lại sau chỉnh sửa; giảm lỗi nghiêm trọng; tăng alignment với rubric/template; giáo viên quay lại dùng hàng tuần. |
| Direction | Workflow + LLM + RAG + Teacher-in-control; không làm chatbot tự do hay Agent tự chủ trong MVP. |

### 1.2 Pain points ưu tiên

| Pain point | Biểu hiện | Mức độ |
|------------|-----------|--------|
| Bắt đầu từ trang trắng | Giáo viên biết bài cần dạy nhưng mất thời gian nghĩ cấu trúc, hoạt động, câu hỏi dẫn dắt và bài tập phù hợp. | Cao |
| Tìm kiếm và chọn lọc nguồn | Tài liệu rải rác, chất lượng không đồng đều, khó biết nội dung có đúng chương trình/mức lớp không. | Cao |
| Khó phân hóa theo trình độ | Một lớp có nhiều nhóm năng lực; cần bài tập cơ bản, chuẩn và nâng cao cùng scaffold khác nhau. | Rất cao |
| Chuyển giáo án thành học liệu | Cùng một nội dung phải biến thành slide outline, worksheet, quiz, trò chơi và rubric. | Cao |
| Rà soát lỗi chuyên môn/sư phạm | AI/tài liệu mạng có thể sai kiến thức, sai đáp án, lệch mục tiêu hoặc không khả thi trong lớp đông. | Rất cao |
| Theo đúng format mẫu chuẩn | Giáo án cần theo mẫu của trường/tổ chuyên môn; nếu sai format, giáo viên vẫn phải chỉnh nhiều. | Cao |

---

## 2. Mục tiêu, non-goals và giả định MVP

### 2.1 Mục tiêu sản phẩm

- Giảm thời gian giáo viên Hóa học tạo bản nháp giáo án và học liệu cho một bài học.
- Tạo đầu ra có cấu trúc, dễ chỉnh sửa, có căn cứ từ tài liệu/chương trình/mẫu giáo án được cung cấp.
- Hỗ trợ phân hóa học liệu theo ít nhất 3 mức độ: cơ bản, chuẩn, nâng cao.
- Giúp giáo viên kiểm soát chất lượng bằng checklist/rubric, evidence và trạng thái phê duyệt.
- So sánh output với mẫu giáo án chuẩn: chỉ ra tiêu chí đã đạt, tiêu chí còn thiếu và mức độ giống format theo từng nhóm.
- Đo được hiệu quả trước-sau qua thời gian tiết kiệm, acceptance rate, lỗi nghiêm trọng, alignment score và retention giáo viên.

### 2.2 Non-goals

- Không thay thế giáo viên hoặc tổ chuyên môn trong quyết định nội dung cuối cùng.
- Không cam kết output dùng ngay 100% mà không cần kiểm tra.
- Không hỗ trợ tất cả môn/lớp trong MVP đầu tiên.
- Không tự động thu thập dữ liệu học sinh cá nhân hoặc điểm số nhạy cảm.
- Không xây Agent tự chủ truy cập nhiều hệ thống trường học trong giai đoạn MVP.
- Không tự động xuất bản giáo án final nếu giáo viên chưa duyệt các phần bắt buộc.

### 2.3 Giả định MVP

| Giả định | Mô tả |
|----------|-------|
| Đối tượng thí điểm | Giáo viên THCS môn Hóa học. Khối lớp cụ thể sẽ được chốt trong discovery dựa trên dữ liệu nguồn, giáo viên tham gia pilot và mẫu giáo án sẵn có. |
| Đầu ra chính | Giáo án nháp 45 phút cho tiết Hóa học, phiếu học tập, 5-10 câu hỏi kiểm tra nhanh, đáp án/hướng dẫn chấm và slide outline. |
| Nguồn dữ liệu | Tài liệu bài học/SGK do giáo viên cung cấp, lesson objectives, mẫu giáo án chuẩn đã duyệt, rubric/checklist của tổ chuyên môn, học liệu Hóa học được phép sử dụng. |
| Cách triển khai | Web app có đăng nhập tài khoản, form nhập ngữ cảnh bài học, RAG trên nguồn đã nạp, trình xem/chỉnh sửa output theo module, export DOCX và lưu feedback. |
| Ranh giới AI | AI chỉ đề xuất; giáo viên duyệt từng phần trước khi xuất bản/export hoặc sử dụng trên lớp. |
| Auth/User Accounts | Bắt buộc trong MVP. Mọi project, tài liệu nguồn, output và feedback phải gắn với user sở hữu và quyền truy cập. |

---

## 3. Người dùng, stakeholder và jobs-to-be-done

### 3.1 Persona chính

| Persona | Nỗi đau | Giá trị cần có |
|---------|---------|----------------|
| Giáo viên Hóa học mới | Thiếu kinh nghiệm thiết kế hoạt động; cần dàn ý, ví dụ, câu hỏi gợi mở, classroom instructions và checklist giáo án. | Nhanh có bản nháp đúng cấu trúc, đúng mẫu, dễ học từ mẫu. |
| Giáo viên Hóa học kinh nghiệm | Không thiếu chuyên môn nhưng thiếu thời gian; muốn biến ý tưởng thành nhiều loại học liệu nhanh hơn. | Tạo biến thể worksheet, quiz, slide outline và phân hóa nội dung. |
| Tổ trưởng chuyên môn | Cần chuẩn hóa chất lượng giáo án/học liệu và quản lý thư viện tài nguyên dùng chung. | Rubric, trạng thái duyệt, nguồn tham chiếu, format similarity và thư viện học liệu. |
| Giáo viên lớp phân hóa mạnh | Một lớp có học sinh yếu, trung bình, khá giỏi; cùng một tài liệu không phù hợp cho tất cả. | Bài tập 3 mức, scaffold, nhiệm vụ mở rộng và gợi ý hỗ trợ. |

### 3.2 Jobs-to-be-done

- Khi chuẩn bị một bài dạy Hóa học mới, giáo viên muốn nhập lớp/chủ đề/mục tiêu/kỹ năng trọng tâm để nhận bản nháp giáo án đủ cấu trúc thay vì bắt đầu từ trang trắng.
- Khi lớp có nhiều trình độ, giáo viên muốn tạo nhiều biến thể bài tập và hoạt động để mỗi nhóm học sinh có nhiệm vụ phù hợp.
- Khi cần giải thích khái niệm/ngữ pháp/từ vựng khó, giáo viên muốn có ví dụ đời sống, câu hỏi gợi mở và cách diễn giải phù hợp lứa tuổi.
- Khi cần nộp giáo án hoặc chia sẻ tổ chuyên môn, giáo viên muốn output rõ ràng, có căn cứ, đúng format mẫu và dễ export.
- Khi upload mẫu giáo án chuẩn, giáo viên/tổ trưởng muốn biết output AI đã giống mẫu ở mức nào và còn thiếu những mục nào.

---

## 4. Workflow hiện tại và workflow tương lai

### 4.1 Current-state workflow

| Bước | Mô tả | Nút thắt |
|------|-------|----------|
| 1 | Đọc chương trình, kế hoạch dạy học và tài liệu nguồn | Tài liệu nằm nhiều nơi; khó chuyển nhanh thành mục tiêu/hoạt động cụ thể. |
| 2 | Xác định mục tiêu và cấu trúc tiết học | Cần cân bằng kiến thức, kỹ năng, hoạt động, thời lượng và năng lực lớp. |
| 3 | Tìm ví dụ, bài tập, hoạt động | Nguồn chất lượng không đồng đều; tốn thời gian chọn lọc. |
| 4 | Soạn giáo án và hoạt động | Bước tốn công nhất; cần năng lực sư phạm cao. |
| 5 | Tạo học liệu đi kèm | Phải tái biên soạn cùng một nội dung thành nhiều định dạng. |
| 6 | Chỉnh format theo mẫu chuẩn | Mẫu giáo án của trường/tổ chuyên môn có thể khác nhau; phải chỉnh thủ công. |
| 7 | Rà soát, chỉnh sửa, dạy và ghi nhận kinh nghiệm | Feedback sau lớp thường rời rạc, khó tái sử dụng. |

### 4.2 Future-state workflow với EduDraft AI

Workflow chính thức gồm **6 bước** giáo viên đi qua. Nguyên tắc: chọn template trước → cấp nguồn SGK → LLM nhận diện & điền → giáo viên rà soát (đặc biệt PTHH & an toàn) → export.

| Bước | AI/hệ thống làm gì | Giáo viên làm gì | Output |
|------|--------------------|------------------|--------|
| 1 | Hiển thị thư viện template | Chọn **template CV 5512 có sẵn** hoặc **upload template riêng của trường** | Khung giáo án (các section bắt buộc) được chọn. |
| 2 | Hiển thị template + **form thu thông tin** | Nhập **lớp, bộ sách (KNTT/CTST/Cánh diều), tên bài, số tiết** | Ngữ cảnh bài học. |
| 3 | LLM **đọc SGK (vision/PDF)** và **tự nhận diện loại bài** (có thí nghiệm hay không) | **Upload SGK (PDF/ảnh)** → **xác nhận** loại bài LLM đề xuất | Nguồn SGK + loại bài đã xác nhận (quyết định yêu cầu an toàn). |
| 4 | LLM **sinh giáo án đã điền đầy đủ vào template** + **học liệu** (phiếu học tập, bài tập, câu hỏi/quiz, đáp án) trong cùng một lượt | (chờ) | Giáo án hoàn chỉnh + học liệu (draft). |
| 5 | Hiển thị từng phần kèm checklist 13 tiêu chí (nhấn mạnh **PTHH** & **an toàn**) | **Xem, sửa hoặc sinh lại từng phần**; rà PTHH và lưu ý an toàn | Giáo án + học liệu đã được giáo viên duyệt. |
| 6 | Render **file Word** (giáo án + học liệu), công thức hóa học hiển thị đúng | Tải file Word | File .docx hoàn chỉnh. |

> **Ghi chú grounding:** code đã có sẵn **RAG semantic (chunk → embedding → top-k qua ChromaDB)** và giữ nguyên cho MVP — nguồn SGK của bài được chunk + truy xuất top-k đưa vào prompt. Hybrid retrieval + reranking + thư viện nhiều tài liệu để P1 (xem FR-11).
>
> **Lưu ý phụ thuộc:** workflow này cần các P0 **chưa build**: FR-16 (template), FR-02 ảnh/PDF + FR-03 vision auto-fill, FR-18 (nhận diện loại bài), FR-13 enforce. Gợi ý mô phỏng PhET/video (FR-17) và evaluate rubric chi tiết (FR-06b) **không nằm trong 6 bước cốt lõi** — giữ ở P1.

> **Ghi chú grounding:** code đã có sẵn **RAG semantic (chunk → embedding → top-k qua ChromaDB)** và giữ nguyên cho MVP — nguồn SGK của bài được chunk + truy xuất top-k đưa vào prompt. Hybrid retrieval + reranking + thư viện nhiều tài liệu để P1 (xem FR-11).

---

## 5. Phạm vi MVP và yêu cầu chức năng

### 5.1 MVP scope

| Phạm vi | Nội dung |
|---------|----------|
| In scope — P0 (6 bước cốt lõi) | Auth/User Accounts; **chọn template CV 5512 / upload template trường** (FR-16); **form thông tin: lớp, bộ sách, tên bài, số tiết** (FR-01); **upload SGK PDF/ảnh + vision** (FR-02); **tự nhận diện loại bài có thí nghiệm + xác nhận** (FR-18); RAG semantic trên nguồn; **sinh giáo án điền vào template + học liệu (phiếu học tập, bài tập, câu hỏi, đáp án) cùng lượt** (FR-03/04); checklist 13 tiêu chí nhấn mạnh **PTHH & an toàn** (FR-06a/13/14); xem/sửa/sinh lại từng phần (FR-07); **export Word** (FR-08). |
| In scope — P1 | Phân quyền theo vai trò; biến thể 3 mức nâng cao; lưu thư viện cá nhân/tổ; **gợi ý mô phỏng PhET + video** (FR-17); **evaluate rubric chi tiết lai rule+LLM** (FR-06b); enforce chặn export khi safety fail (FR-13); feedback diff; lịch sử phiên bản; export PDF; dashboard metrics. |
| Out of scope (P2+) | Agent tự chủ / web research mở; tích hợp LMS/SIS; phân tích điểm học sinh cá nhân; hỗ trợ mọi môn/lớp; tự động xuất bản không cần duyệt. |

### 5.2 Functional requirements

**Môn chốt cho MVP: Hóa học THCS.** Cột Trạng thái phản ánh code thực tế tại 2026-06-14 (✅ Done / ⚠️ Một phần / ❌ Chưa làm).

Các FR được **nhóm theo 6 bước workflow** (Ch.4.2) để dễ đọc; **mã FR giữ nguyên** (không liền số vì là định danh ổn định cho traceability, không phải thứ tự).

**Nền tảng — xuyên suốt mọi bước**

| ID | Tên | Ưu tiên | Trạng thái | Mô tả |
|----|-----|---------|-----------|-------|
| FR-00 | Auth & User Accounts | P0 | ✅ Done | Đăng nhập + token (Bearer); mỗi lesson project, tài liệu nguồn, output và feedback gắn với user sở hữu. Phân quyền theo vai trò tách sang FR-12. |
| FR-11 | Grounding nguồn (RAG semantic) | P0 | ✅ Done | **Code đã làm RAG semantic**: chunk → embedding → `retrieve_from_chunks` semantic top-k (`src/services/retrieval.py` + `src/rag`). Hybrid retrieval + reranking + thư viện nhiều tài liệu → P1. |

**Bước 1 — Chọn template**

| ID | Tên | Ưu tiên | Trạng thái | Mô tả |
|----|-----|---------|-----------|-------|
| FR-16 | Thư viện mẫu giáo án (khung CV 5512) | P0 | ❌ Chưa làm | **Khung mẫu CV 5512 có sẵn** (định nghĩa section bắt buộc) + cho **upload template riêng của trường**; kèm **1–2 giáo án mẫu làm few-shot exemplar** khi gen (tách bạch "ví dụ tham khảo", không nhồi vào output). |

**Bước 2 — Form thông tin**

| ID | Tên | Ưu tiên | Trạng thái | Mô tả |
|----|-----|---------|-----------|-------|
| FR-01 | Tạo Lesson Project + form thông tin | P0 | ⚠️ Một phần | **Đã có:** khối lớp, thời lượng, mục tiêu, key concepts, loại bài, trình độ HS, bối cảnh lớp (thiết bị, hóa chất, an toàn). **Cần thêm:** **bộ sách** (KNTT/CTST/Cánh diều), **tên bài**, **số tiết**; form hiển thị cùng template đã chọn. |

**Bước 3 — Upload SGK + nhận diện loại bài**

| ID | Tên | Ưu tiên | Trạng thái | Mô tả |
|----|-----|---------|-----------|-------|
| FR-02 | Input nguồn SGK: text + ảnh/PDF | P0 | ⚠️ Một phần | **Đã có:** dán text. **Cần thêm:** **upload ảnh/PDF SGK** (vision LLM/PDF parse). Nguồn gắn project + owner; việc sửa diễn ra ở output. Metadata đầy đủ + DOCX → P1. |
| FR-18 | Tự nhận diện loại bài (có thí nghiệm) | P0 | ❌ Chưa làm | LLM **đọc SGK và phân loại loại bài** (lý thuyết / có thí nghiệm-thực hành…), **hiển thị để giáo viên xác nhận/sửa** trước khi sinh. Kết quả quyết định yêu cầu an toàn (liên kết FR-13). |

**Bước 4 — Sinh giáo án + học liệu (cùng lượt)**

| ID | Tên | Ưu tiên | Trạng thái | Mô tả |
|----|-----|---------|-----------|-------|
| FR-03 | Sinh giáo án | P0 | ⚠️ Một phần | **Đã có:** LLM sinh giáo án text theo schema cố định (overview, mục tiêu, key concepts, **PTHH**, procedure theo phút, GV–HS, materials, **safety_notes**), 3 call, có mock fallback. **Chưa có:** điền vào template *đã chọn* (phụ thuộc FR-16); đánh dấu low-confidence cho text trích từ ảnh. |
| FR-04 | Sinh học liệu | P0 | ✅ Done | Phiếu học tập, bài tập, 5-10 câu hỏi/quiz, answer key + slide outline. **Sinh cùng lượt với giáo án** (bước 4), không tách gate riêng. |
| FR-05 | Phân hóa nội dung | P0 | ✅ Done (cơ bản) | Biến thể 3 mức: cơ bản / chuẩn / nâng cao. Nút "sinh lại theo độ khó" cho từng worksheet/quiz → P1. |
| FR-14 | Phương trình & công thức hóa học | P0 | ✅ Done | Sinh `chemical_equations`; render chỉ số dưới/trên, ion, mũi tên phản ứng đúng trên UI và DOCX. Quy ước **Unicode thuần, không LaTeX**. |

**Bước 5 — Review & duyệt (nhấn mạnh PTHH & an toàn)**

| ID | Tên | Ưu tiên | Trạng thái | Mô tả |
|----|-----|---------|-----------|-------|
| FR-06a | Quality checklist | P0 | ✅ Done | Checklist **13 tiêu chí rule-based** pass/warn/fail kèm evidence + gợi ý sửa; tự tính lại khi lưu; điều khiển vòng lặp regenerate. Danh sách: Phụ lục D. |
| FR-13 | Safety gate cho bài thí nghiệm | P0 | ⚠️ Một phần | **Đã có:** thiếu `safety_notes` ở bài thí nghiệm → checklist tính **FAIL** (`checklist.py`). **Chưa có:** *enforce* — `export.docx` vẫn cho export bất kể fail; cần chặn export final khi safety fail. |
| FR-07 | Editor theo module | P0 | ⚠️ Một phần | Xem/sửa/sinh lại từng khối, lưu → checklist tự tính lại, xem nguồn. Khóa phần đã duyệt + đổi độ khó tại chỗ → P1. |

**Bước 6 — Export**

| ID | Tên | Ưu tiên | Trạng thái | Mô tả |
|----|-----|---------|-----------|-------|
| FR-08 | Export Word | P0 | ✅ Done | Xuất DOCX (giáo án + học liệu), **công thức hóa học hiển thị đúng chỉ số dưới (vd H₂SO₄)**. PDF/PPT outline → P1. Chặn export final tới khi duyệt phần bắt buộc → P1. |

**Mở rộng — P1+ (ngoài 6 bước cốt lõi)**

| ID | Tên | Ưu tiên | Trạng thái | Mô tả |
|----|-----|---------|-----------|-------|
| FR-06b | Rubric/template alignment | P1 | ❌ Chưa làm | Upload mẫu chuẩn/rubric → trích tiêu chí + format, đánh giá theo từng tiêu chí, evidence trong draft & mẫu, **format similarity breakdown** (xem Ch.5.4). |
| FR-17 | Gợi ý mô phỏng & video | P1 | ❌ Chưa làm | Map chủ đề Hóa → **link PhET** + **gợi ý từ khóa video**; P1 YouTube API + whitelist; P2 web research mở. Giáo viên duyệt link trước khi dùng cho HS. |
| FR-15 | Gợi ý thí nghiệm an toàn | P1 | ❌ Chưa làm | Gợi ý thí nghiệm khả thi theo hóa chất + thiết bị khai báo; thiếu thiết bị/độc hại → đề xuất mô phỏng/quan sát thay thế. |
| FR-12 | Phân quyền theo vai trò (RBAC) | P1 | ❌ Chưa làm | Vai trò: giáo viên / tổ trưởng / admin; giáo viên thấy của mình, tổ trưởng thấy của tổ. |
| FR-09 | Feedback capture | P1 | ❌ Chưa làm | Ghi nhận phần giữ/sửa/bỏ và rating để đo acceptance rate. |
| FR-10 | Library | P1 | ❌ Chưa làm | Lưu học liệu cá nhân/tổ chuyên môn, tìm lại theo lớp/bài. |

### 5.3 User stories và acceptance criteria chính

| ID | User story | Acceptance criteria | Related FRs |
|----|-----------|---------------------|-------------|
User stories sắp theo đúng **6 bước workflow** (Ch.4.2). Cột Related FRs dùng mã FR ở mục 5.2.

| ID | Bước | User story | Acceptance criteria | Related FRs |
|----|------|-----------|---------------------|-------------|
| US-00 | Nền tảng | Là giáo viên, tôi muốn đăng nhập để quản lý lesson projects và tài liệu của mình. | Đăng nhập/đăng xuất được; chỉ thấy project/tài liệu mình có quyền; mọi output gắn owner + timestamp. | FR-00, NFR-01 |
| US-01 | 1 | Là giáo viên, tôi muốn chọn khung CV 5512 có sẵn hoặc upload template của trường để giáo án ra đúng mẫu. | Chọn được template có sẵn hoặc upload template riêng; khung section hiển thị để giáo án sinh ra bám đúng. | FR-16 |
| US-02 | 2 | Là giáo viên, tôi muốn nhập thông tin bài (lớp, bộ sách, tên bài, số tiết) để hệ thống có ngữ cảnh. | Form thu đủ lớp, **bộ sách (KNTT/CTST/Cánh diều)**, tên bài, số tiết; hiển thị cùng template đã chọn; validate trường bắt buộc. | FR-01 |
| US-03 | 3 | Là giáo viên, tôi muốn upload SGK (PDF/ảnh) và để AI nhận diện loại bài, tôi chỉ xác nhận. | Upload PDF/ảnh được; AI **đề xuất loại bài (có thí nghiệm hay không)**; giáo viên xác nhận/sửa trước khi sinh. | FR-02, FR-18 |
| US-04 | 4 | Là giáo viên, tôi muốn AI sinh giáo án điền đầy đủ vào template kèm học liệu, thay vì bắt đầu từ trang trắng. | Một lượt sinh ra giáo án đầy đủ (mục tiêu, tiến trình GV–HS, **PTHH**, an toàn) **và** học liệu (phiếu học tập, bài tập, quiz, đáp án), bám nguồn SGK, trạng thái draft; bản đầu hiển thị ≤ 90s. | FR-03, FR-04, FR-05, FR-14, FR-11, NFR-03 |
| US-05 | 5 | Là giáo viên, tôi muốn xem/sửa/sinh lại từng phần, đặc biệt rà PTHH và an toàn trước khi dùng. | Checklist 13 tiêu chí pass/warn/fail + evidence; sửa/sinh lại từng module; bài thí nghiệm thiếu an toàn → cảnh báo fail; checklist tự tính lại khi lưu. | FR-06a, FR-07, FR-13, FR-14 |
| US-06 | 6 | Là giáo viên, tôi muốn xuất file Word gồm giáo án + học liệu để nộp/chia sẻ. | DOCX giữ format rõ, có giáo án + học liệu, công thức hóa học hiển thị đúng (vd H₂SO₄). | FR-08 |
| US-07 (P1) | — | Là tổ trưởng chuyên môn, tôi muốn so sánh giáo án với rubric/mẫu chuẩn của tổ. | Upload rubric/mẫu chuẩn → hiển thị tiêu chí đạt/thiếu, evidence trong draft & mẫu, format similarity theo nhóm. | FR-06b, FR-16, NFR-05 |

### 5.4 Làm rõ FR-06b: Rubric/template alignment output (P1)

FR-06b không chỉ là "AI tự chấm giáo án đạt bao nhiêu phần trăm". Đây là tính năng **P1** (ngoài 6 bước cốt lõi; review trong MVP dùng checklist FR-06a). Khi giáo viên upload mẫu giáo án chuẩn hoặc rubric, hệ thống cần:

1. Trích xuất các tiêu chí và cấu trúc chính từ mẫu chuẩn.
2. So sánh giáo án AI tạo ra với các tiêu chí đó.
3. Chỉ ra từng tiêu chí đã đạt/chưa đạt/cần xem lại.
4. Đưa evidence cụ thể: đoạn trong output AI, section trong mẫu chuẩn hoặc lý do cảnh báo.
5. Tính format similarity theo từng nhóm, không chỉ một con số tổng.

#### 5.4.1 Checklist evidence bắt buộc

| Nhóm kiểm tra | Output bắt buộc |
|---------------|-----------------|
| Rubric criteria | Danh sách tiêu chí trích xuất được từ rubric/mẫu giáo án chuẩn. |
| Pass/Warn/Fail | Trạng thái từng tiêu chí: đạt, cần xem lại, chưa đạt. |
| Evidence trong bản nháp | Đoạn/section trong giáo án AI tạo ra chứng minh tiêu chí được đáp ứng. |
| Evidence từ mẫu chuẩn | Section/heading/tiêu chí trong mẫu chuẩn được dùng làm căn cứ. |
| Format match | Tỷ lệ giống format theo từng nhóm: heading, thứ tự section, trường bắt buộc, bảng hoạt động, phần đánh giá, phần học liệu. |
| Missing items | Các mục còn thiếu hoặc khác mẫu cần giáo viên bổ sung. |
| Suggested fix | Gợi ý sửa cụ thể cho từng lỗi/warning. |

#### 5.4.2 Ví dụ output Review Panel

| Tiêu chí từ mẫu chuẩn | Trạng thái | Evidence trong giáo án AI | Evidence từ mẫu chuẩn | Gợi ý sửa |
|-----------------------|-----------|---------------------------|-----------------------|-----------|
| Có mục tiêu bài học | Pass | Section "Objectives" có 3 learning outcomes | Mẫu chuẩn yêu cầu mục "Objectives" | Không cần sửa |
| Có warm-up activity | Pass | "Vocabulary guessing game - 5 mins" | Mẫu chuẩn có phần "Warm-up" | Không cần sửa |
| Có bảng hoạt động GV-HS | Warn | Có hoạt động nhưng chưa tách rõ Teacher/Students activities | Mẫu chuẩn dùng bảng "Teacher's activities / Students' activities" | Tách bảng hoạt động thành 2 cột GV-HS |
| Có quick assessment | Pass | "Quick check - 5 questions" | Mẫu chuẩn yêu cầu assessment cuối tiết | Không cần sửa |
| Có homework | Fail | Không tìm thấy section homework | Mẫu chuẩn có mục "Homework" | Thêm phần homework 3-5 phút |
| Có anticipated difficulties & solutions | Fail | Không tìm thấy mục tương ứng | Mẫu chuẩn có mục "Anticipated difficulties" | Thêm dự kiến khó khăn và cách xử lý |

#### 5.4.3 Ví dụ format similarity breakdown

| Nhóm format | Điểm giống mẫu | Evidence / nhận xét |
|-------------|----------------|---------------------|
| Heading/section match | 90% | Có Objectives, Warm-up, Practice, Assessment; thiếu Homework. |
| Thứ tự các phần | 80% | Assessment đặt đúng cuối tiết; phần worksheet đang chen giữa Practice. |
| Required fields | 75% | Có class, lesson title, duration; thiếu teaching aids. |
| Activity table structure | 65% | Có hoạt động theo thời lượng nhưng chưa tách rõ GV-HS. |
| Assessment section | 90% | Có quick check, đáp án và hướng dẫn chấm. |
| Overall format similarity | 80% | Điểm tổng hợp từ các nhóm trên; không được hiển thị đơn lẻ nếu thiếu checklist evidence. |

---

## 6. Yêu cầu AI/RAG, dữ liệu và an toàn

### 6.1 Kiến trúc AI mức cao

EduDraft AI nên là workflow có kiểm soát, không phải chatbot tự do. Các bước gồm:

`Auth/User Context → Chọn khung mẫu → Nhập nguồn SGK (text/ảnh/PDF) → RAG semantic retrieve top-k → "Sinh giáo án" (LLM điền vào khung) → Teacher sửa & xác nhận → Học liệu + gợi ý PhET/video → Evaluation (rule + rubric LLM) → Teacher review → Export → Feedback logging.`

| Thành phần | Vai trò | Yêu cầu kiểm soát |
|------------|---------|-------------------|
| Auth/User Accounts | Xác định user, role, quyền truy cập tài liệu/project/output. | Bắt buộc với mọi P0 flow; không truy cập tài liệu ngoài quyền. |
| Vision/OCR | Trích text từ ảnh SGK giáo viên upload. | **Bắt buộc giáo viên xem & sửa text trước khi gen**; không tự dùng text OCR chưa duyệt. |
| LLM generation | Sinh nháp giáo án (theo khung mẫu), worksheet, câu hỏi, đáp án, biến thể độ khó. | Prompt có schema; few-shot từ mẫu chuẩn; không tự bịa nguồn; công thức Unicode thuần. |
| RAG | Truy xuất chương trình, mẫu giáo án, tài liệu trường, học liệu đã duyệt và rubric. | Cần metadata: môn, lớp, chương/bài, nguồn, năm, trạng thái duyệt, quyền sử dụng, owner. |
| Gợi ý mô phỏng/video | Map chủ đề → link PhET + từ khóa video (P1: YouTube whitelist). | Chỉ nguồn an toàn/đã duyệt; giáo viên duyệt link trước khi dùng cho HS. |
| Quality checker | Checklist 13 tiêu chí (rule) + evaluate rubric (LLM) — alignment, độ khó, thời lượng, đáp án, an toàn, format similarity. | Có pass/warn/fail; fail thì yêu cầu giáo viên duyệt kỹ hoặc sinh lại; rubric LLM chạy temperature ≈ 0. |
| Human-in-the-loop | Giáo viên chỉnh, duyệt, khóa module và quyết định bản cuối. | Không có nút tự động xuất bản final không qua duyệt. |
| Logging | Ghi lại prompt/input tối thiểu, output, model/prompt version, token cost, rating. | Không lưu dữ liệu học sinh cá nhân nếu không cần. |

**Stack thực tế (khớp code repo tại 2026-06-14):**

| Lớp | Công nghệ |
|-----|-----------|
| AI Agent / workflow | LangGraph + LangChain (validate → retrieve → core → materials → quiz → merge → checklist → regen) |
| LLM | OpenAI-compatible `gpt-4o-mini` (mặc định) + **mock fallback** khi không có API key. **Lưu ý: gen từ ảnh SGK cần model có vision** (vd gpt-4o / Claude vision) — gpt-4o-mini text không đủ. |
| RAG vector store | **ChromaDB** (semantic search top-k); hybrid + rerank → P1 |
| Backend | FastAPI + Uvicorn, SQLAlchemy 2.0 |
| Database | SQLite (dev) / PostgreSQL (docker-compose) |
| Frontend | React + Vite |
| Export | python-docx (công thức Hóa subscript đúng) |

### 6.2 RAG pipeline chi tiết cho MVP

| Bước | Tên bước | Mô tả | Output |
|------|----------|-------|--------|
| 1 | Document ingestion | Nhận tài liệu Hóa học, mẫu giáo án chuẩn, rubric/checklist và học liệu đã duyệt. | Raw documents gắn owner/quyền truy cập. |
| 2 | Parsing & normalization | Tách nội dung theo heading, bảng, mục tiêu bài học, hoạt động, câu hỏi, đáp án, rubric criteria và metadata. | Normalized text/structure. |
| 3 | Metadata tagging | Gắn metadata: môn, lớp, bài/unit, kỹ năng, nguồn, năm, trạng thái duyệt, quyền sử dụng, owner, loại tài liệu. | Metadata chuẩn hóa cho filter. |
| 4 | Chunking | Chia tài liệu thành chunks theo cấu trúc sư phạm: lesson objective, activity, language focus, worksheet, rubric item, assessment. | Chunks có ID và metadata. |
| 5 | Embedding & indexing | Tạo vector index và keyword index để hỗ trợ hybrid retrieval. | Vector index + keyword index. |
| 6 | Retrieval with filters | Truy xuất theo môn Hóa học, lớp, bài/unit, kỹ năng, trạng thái duyệt và quyền truy cập của user. | Candidate passages. |
| 7 | Reranking | Sắp xếp lại nguồn theo độ liên quan với mục tiêu bài học và output cần tạo. | Top-k evidence passages. |
| 8 | Generation grounding | LLM sinh bản nháp theo schema, ưu tiên dùng nguồn được truy xuất và không tự bịa nguồn. | Draft lesson/modules. |
| 9 | Quality checking | Checker đánh giá alignment, độ khó, thời lượng, đáp án, format similarity, rubric criteria và cảnh báo rủi ro. | Checklist pass/warn/fail. |
| 10 | Evidence mapping | Mỗi checklist item có evidence: đoạn output tương ứng, nguồn tham chiếu hoặc lý do cảnh báo. | Review panel có evidence. |

### 6.3 Dữ liệu cần có

| Nhóm dữ liệu | Chi tiết |
|--------------|----------|
| Must-have | Tài liệu bài học/SGK do giáo viên cung cấp; mẫu giáo án chuẩn; rubric/checklist; mục tiêu/chương trình môn Hóa học được phép sử dụng; metadata quyền truy cập. |
| Nice-to-have | Thư viện học liệu đã duyệt, lịch sử chỉnh sửa của giáo viên, feedback sau lớp, style/template của từng trường/tổ. |
| Not needed trong MVP | Dữ liệu điểm số cá nhân học sinh, hồ sơ nhạy cảm, tích hợp LMS/SIS, agent tự truy cập hệ thống trường học. |

### 6.4 Non-functional requirements

| ID | Nhóm | Yêu cầu |
|----|------|---------|
| NFR-01 | Bảo mật | Bắt buộc có Auth/User Accounts; phân quyền theo user/tổ/trường; không public tài liệu nội bộ; log tối thiểu; tài liệu chỉ truy cập theo quyền. |
| NFR-02 | Độ tin cậy | Output luôn có trạng thái draft; cảnh báo khi thiếu nguồn, thiếu evidence, lệch rubric hoặc độ tự tin thấp. |
| NFR-03 | Hiệu năng | Với input chuẩn, Time-to-first-draft ≤ 60 giây cho bản nháp đầu tiên ở điều kiện hệ thống bình thường. Với acceptance test end-to-end của US-01, bản nháp phải hiển thị trong ≤ 90 giây từ lúc submit. |
| NFR-04 | Khả dụng | Giao diện form đơn giản; giáo viên không cần viết prompt dài; các trường bắt buộc có gợi ý mẫu. |
| NFR-05 | Khả năng truy vết | Mỗi output có nguồn tham chiếu, checklist evidence, model/prompt version, thời điểm tạo, người tạo và người duyệt. |
| NFR-06 | Chi phí | Theo dõi token/cost per lesson; có giới hạn retry/generate lại. |

**Giải thích NFR-03 và US-01 threshold:**

- **NFR-03 ≤ 60 giây** là target kỹ thuật cho trường hợp input chuẩn, dữ liệu đã index, hệ thống hoạt động bình thường.
- **US-01 ≤ 90 giây** là acceptance criteria end-to-end từ góc nhìn giáo viên: tính từ lúc bấm submit đến khi bản nháp đầu tiên hiển thị.
- Hai mốc này nên được giữ riêng để vừa có target kỹ thuật, vừa có ngưỡng nghiệm thu sản phẩm.

---

## 7. Metrics, evaluation plan và tiêu chí nghiệm thu

### 7.1 Product metrics

| Metric | Định nghĩa | Ý nghĩa / Target MVP đề xuất |
|--------|-----------|------------------------------|
| North Star | Số giáo án/học liệu được giáo viên duyệt và sử dụng lại mỗi tuần | Thể hiện giá trị thật, không chỉ số lần generate. |
| Time-to-first-draft | Thời gian từ input đến bản nháp đầu tiên | Input chuẩn: ≤ 60s; end-to-end AC: ≤ 90s. |
| Teacher acceptance rate | Tỷ lệ nội dung AI được giữ lại sau chỉnh sửa | Phản ánh chất lượng bản nháp. |
| Curriculum alignment score | Điểm bám mục tiêu/chương trình theo rubric | Đảm bảo đúng chuyên môn/chương trình. |
| Critical error rate | Tỷ lệ lỗi kiến thức, **sai PTHH/đáp án**, lệch chuẩn, hoạt động không khả thi | Metric an toàn bắt buộc. |
| Safety-flag recall (Hóa) | Tỷ lệ bài có thí nghiệm/hóa chất được hệ thống cảnh báo an toàn đúng | Critical: ≥ 95% bài thí nghiệm phải bị bắt thiếu safety (FR-13). |
| Lesson-type detection accuracy | Độ chính xác AI nhận diện loại bài (có thí nghiệm hay không) so với giáo viên xác nhận | Target: ≥ 85% (FR-18). |
| SGK extraction accuracy | Độ chính xác text/PTHH trích từ ảnh/PDF SGK (vision) | Target: ≥ 90% ký tự/PTHH đúng sau giáo viên duyệt (FR-02). |
| Auth coverage | Tỷ lệ chức năng P0 yêu cầu user context/permission | Target: 100% P0 flows có user ownership/permission check. |
| Weekly active teachers | Số giáo viên dùng công cụ hàng tuần | Đo adoption thật trong chu kỳ soạn bài. |
| _(P1)_ Format similarity evidence coverage | Tỷ lệ tiêu chí format/rubric có evidence rõ ràng (FR-06b) | Target: ≥ 80% checklist items có evidence. |
| _(P1)_ Rubric extraction success rate | Tỷ lệ mẫu giáo án/rubric upload trích xuất thành checklist usable (FR-06b) | Target: ≥ 80% trong test set. |

### 7.2 Eval plan

| Hạng mục | Cách thực hiện |
|----------|----------------|
| Test set | 20-30 bài học Hóa học THCS (lớp 8-9) phủ cả **bài lý thuyết và bài có thí nghiệm**, đa dạng **bộ sách (KNTT/CTST/Cánh diều)**; mỗi bài có ảnh/PDF SGK nguồn, loại bài, lớp, số tiết. |
| Eval rubric | Bám mục tiêu, đúng chuyên môn, **PTHH chính xác**, **an toàn thí nghiệm**, phù hợp lứa tuổi, khả thi lớp học, phân hóa, dễ chỉnh sửa, nguồn rõ, đúng format template. |
| Human evaluation | Ít nhất 3-5 giáo viên Hóa/tổ chuyên môn chấm output theo rubric 1-5 và ghi chú lỗi nghiêm trọng (đặc biệt sai PTHH, thiếu an toàn). |
| A/B baseline | So sánh thời gian giáo viên tự soạn từ đầu với thời gian dùng EduDraft AI rồi chỉnh sửa. |
| OCR/vision eval | Kiểm tra độ chính xác trích text + PTHH từ ảnh/PDF SGK; tỷ lệ giáo viên phải sửa lại. |
| Lesson-type eval | So loại bài AI nhận diện (FR-18) với nhãn giáo viên trên test set. |
| HITL thresholds | Thiếu nguồn, sai PTHH/đáp án, **bài thí nghiệm thiếu an toàn**, mơ hồ chuyên môn hoặc rủi ro cao → trạng thái cần giáo viên duyệt kỹ / không cho export final. |
| RAG evaluation | Kiểm tra retrieval hit rate theo mục tiêu bài học, độ chính xác metadata filter và chất lượng evidence mapping. |

### 7.3 Tiêu chí nghiệm thu MVP

Theo đúng 6 bước workflow (Ch.4.2):

- **(Nền tảng)** Giáo viên đăng nhập, tạo lesson project và quản lý tài liệu/output theo quyền truy cập.
- **(Bước 1-2)** Chọn được template CV 5512 / upload template trường; form thu đủ lớp, **bộ sách, tên bài, số tiết**.
- **(Bước 3)** Upload SGK PDF/ảnh; AI nhận diện loại bài (có thí nghiệm hay không); giáo viên xác nhận được.
- **(Bước 4)** Một lượt sinh ra giáo án điền đầy đủ vào template **và** ≥ 2 loại học liệu; bản đầu hiển thị ≤ 90 giây; bám nguồn SGK.
- **(Bước 5)** Output chỉnh sửa/sinh lại theo module; mỗi output có checklist + evidence + trạng thái duyệt; **bài thí nghiệm thiếu an toàn bị cảnh báo**; PTHH rà được.
- **(Bước 6)** Export file Word (giáo án + học liệu) không lỗi format nghiêm trọng, công thức hóa học đúng.
- Trong pilot, giáo viên đánh giá chất lượng trung bình ≥ 4/5 sau chỉnh sửa nhẹ/trung bình.
- Critical error rate thấp; mọi lỗi nghiêm trọng (sai PTHH, thiếu an toàn) được phát hiện hoặc chuyển trạng thái cần duyệt.
- Đo được time saved, acceptance rate, weekly active teachers, lesson-type detection accuracy và safety-flag recall.
- _(P1)_ Khi upload rubric/mẫu chuẩn: hiển thị tiêu chí đạt/thiếu và format similarity breakdown (FR-06b).

---

## 8. Rủi ro, rollout plan và câu hỏi mở

### 8.1 Rủi ro và mitigation

| Rủi ro | Tác động | Giảm thiểu |
|--------|----------|------------|
| AI sai kiến thức hoặc đáp án | Học sinh hiểu sai, giáo viên mất niềm tin | RAG nguồn đã duyệt, quality checker, teacher approval, cảnh báo nguồn yếu. |
| Lệch chương trình | Giáo án không đạt yêu cầu tổ chuyên môn | Alignment checker, metadata chương/bài/lớp, hiển thị nguồn. |
| Output chung chung | Giáo viên phải sửa quá nhiều | Input form bắt buộc bối cảnh lớp, độ khó, thiết bị, thời lượng; template theo môn. |
| Sai format mẫu chuẩn | Giáo viên vẫn phải chỉnh tay nhiều trước khi nộp/chia sẻ | Rubric/template extraction, format similarity breakdown, checklist evidence. |
| Adoption thấp | Công cụ mạnh nhưng không vào workflow thật | UX form đơn giản, editor dễ sửa, export file quen thuộc, pilot với giáo viên thật. |
| Bản quyền tài liệu | Rủi ro pháp lý/đạo đức | Chỉ ingest nguồn được phép; metadata quyền sử dụng; phân quyền thư viện. |
| Dữ liệu học sinh nhạy cảm | Rủi ro privacy | Ẩn danh, không yêu cầu nhập tên/điểm cá nhân trong MVP, chính sách xóa log. |
| Lỗi phân quyền/Auth | Lộ tài liệu nội bộ hoặc output cá nhân | Auth bắt buộc, permission check theo user/role, audit log tối thiểu. |

### 8.2 Rollout plan đề xuất

| Giai đoạn | Deliverable | Trạng thái |
|-----------|-------------|-----------|
| GĐ 0 — Nền lõi (đã làm) | Auth, RAG semantic, generator giáo án + học liệu, checklist 13 tiêu chí, export DOCX, mock fallback. | ✅ Phần lớn xong |
| GĐ 1 — Hoàn thiện 6 bước cốt lõi | Thư viện template CV 5512 + upload template trường (FR-16); upload ảnh/PDF + vision (FR-02); điền vào template đã chọn (FR-03); nhận diện loại bài (FR-18); thêm trường bộ sách/tên bài/số tiết (FR-01); enforce safety gate (FR-13). | ⬜ Đang làm |
| GĐ 2 — Internal eval | Chạy 20-30 test cases Hóa (lý thuyết + thí nghiệm, đa bộ sách); teacher review; đo SGK extraction, lesson-type detection, safety recall; sửa prompt/workflow. | ⬜ |
| GĐ 3 — Pilot | 3-5 giáo viên Hóa dùng trong chu kỳ soạn bài thật; đo time saved, acceptance rate, safety recall. | ⬜ |
| GĐ 4 — Decision | Go/Not Yet/No-Go cho mở rộng lớp/môn; cân nhắc bật P1 (FR-06b rubric, FR-17 PhET/video, RBAC). | ⬜ |

> **Ưu tiên build GĐ 1** (thứ tự gợi ý theo phụ thuộc): FR-16 (template) → FR-01 (form trường mới) → FR-02 ảnh/PDF + vision → FR-18 (nhận diện loại bài) → FR-03 (điền template) → FR-13 (enforce). Đây là 6 việc biến nền lõi đã có thành đúng workflow 6 bước.

### 8.3 Go / Not Yet / No-Go

| Quyết định | Điều kiện áp dụng |
|------------|-------------------|
| Go | Bài toán rõ, có pain point lặp lại, AI có lợi thế với tác vụ ngôn ngữ/học liệu, có thể kiểm soát bằng workflow, RAG evidence và giáo viên duyệt. |
| Not Yet | Nếu chưa có tài liệu nguồn hợp lệ, chưa có rubric/mẫu chuẩn, chưa xác định khối lớp thí điểm hoặc chưa có giáo viên tham gia eval. |
| No-Go | Nếu giải pháp template/thư viện phi AI đã giải quyết đủ tốt, AI không tiết kiệm thời gian rõ ràng, hoặc lỗi chuyên môn vượt ngưỡng chấp nhận. |

### 8.4 Câu hỏi mở

**Đã chốt:** môn = Hóa học THCS (lớp 8-9); workflow = 6 bước; grounding = RAG semantic giữ nguyên; export = DOCX (Word) trước, PDF/PPTX để P1; input = ảnh/PDF/text SGK.

**Còn mở:**
- Nguồn tài liệu/SGK Hóa nào được phép dùng và có quyền rõ ràng (bản quyền 3 bộ sách)?
- Bộ tiêu chí an toàn thí nghiệm Hóa THCS chuẩn để checklist/safety gate bám vào là gì?
- Mức format similarity tối thiểu coi là "đạt" (khi bật FR-06b ở P1)?
- Ngưỡng critical error (sai PTHH/đáp án/an toàn) và quy trình xử lý lỗi định nghĩa thế nào?
- Vai trò cụ thể trong RBAC (FR-12, P1): giáo viên / tổ trưởng / admin trường / admin hệ thống?

---

## Phụ lục A — Problem Statement 9 trường

| Trường | Nội dung |
|--------|----------|
| Actor | Giáo viên phổ thông, ưu tiên giáo viên THCS môn Hóa học trong MVP. |
| Workflow | Đọc chương trình/tài liệu → xác định mục tiêu → tìm nguồn → soạn giáo án → tạo học liệu → so sánh mẫu chuẩn → rà soát/dạy/chỉnh sửa. |
| Bottleneck | Chuyển mục tiêu bài học thành giáo án/học liệu cụ thể, phân hóa, đúng format và khả thi trong lớp. |
| Impact | Tốn thời gian ngoài giờ, chất lượng học liệu không đồng đều, khó cá nhân hóa, khó chuẩn hóa format, giáo viên ít thời gian phản hồi học sinh. |
| Success Metric | Time saved, teacher acceptance rate, curriculum alignment score, format similarity evidence coverage, critical error rate, weekly active teachers. |
| Boundary | AI không tự xuất bản nội dung cuối, không thay giáo viên chấm/duyệt, không xử lý dữ liệu học sinh nhạy cảm trong MVP. |
| AI Entry Point | Sau khi giáo viên đăng nhập, nhập mục tiêu/ngữ cảnh và chọn/upload tài liệu nguồn; AI hỗ trợ tạo nháp, kiểm tra và biến đổi học liệu. |
| Solution Level | Workflow + LLM + RAG; không dùng Agent tự chủ trong MVP. |
| Risk & HITL | Sai kiến thức/lệch chương trình/sai format → checker cảnh báo và bắt buộc giáo viên duyệt; output luôn ở trạng thái draft trước khi export final. |

## Phụ lục B — Gợi ý cấu trúc giao diện MVP

| Màn hình | Bước WF | Chức năng |
|----------|---------|-----------|
| Login / Account | — | Đăng nhập, đăng xuất, xác định vai trò user và quyền truy cập. |
| Dashboard | — | Danh sách lesson projects, trạng thái draft/approved/exported, gần đây, filter theo lớp/bài. |
| Template Picker | 1 | Chọn **template CV 5512 có sẵn** hoặc **upload template riêng của trường**; xem trước các section. |
| Template + Form thông tin | 2 | Hiển thị template đã chọn + form: **lớp, bộ sách (KNTT/CTST/Cánh diều), tên bài, số tiết** (+ bối cảnh lớp). |
| Upload SGK + Xác nhận loại bài | 3 | Upload **PDF/ảnh SGK**; LLM **tự nhận diện loại bài (có thí nghiệm?)** → giáo viên **xác nhận/sửa**. Nút **"Sinh giáo án"**. |
| Workspace (giáo án + học liệu) | 4–5 | LLM điền giáo án vào template **và** sinh học liệu cùng lượt; mỗi phần **xem/sửa/sinh lại**; nhấn mạnh **rà PTHH & an toàn**; checklist 13 tiêu chí. |
| Export | 6 | Xuất **file Word** (giáo án + học liệu), công thức hóa học đúng định dạng. |

## Phụ lục C — Glossary

| Thuật ngữ | Định nghĩa dùng trong PRD |
|-----------|---------------------------|
| Học liệu | Tài nguyên phục vụ tiết học, gồm worksheet, quiz, câu hỏi kiểm tra nhanh, slide outline, handout, activity instruction và rubric/checklist. |
| Giáo án | Kế hoạch dạy học cho một tiết/bài, gồm mục tiêu, tiến trình, hoạt động GV-HS, thời lượng, học liệu, đánh giá và ghi chú sư phạm. |
| Module | Một khối có thể chỉnh sửa độc lập trong bản nháp, ví dụ: mục tiêu, warm-up, practice activity, worksheet, quiz, assessment. |
| Phân hóa | Điều chỉnh bài tập/hoạt động theo trình độ học sinh, tối thiểu 3 mức: cơ bản, chuẩn, nâng cao. |
| Alignment | Mức độ output bám với mục tiêu bài học, chương trình, rubric và nguồn tài liệu đã duyệt. |
| Rubric | Bộ tiêu chí dùng để đánh giá chất lượng giáo án/học liệu. |
| Evidence | Bằng chứng cụ thể cho một checklist item, gồm đoạn trong output, đoạn nguồn hoặc lý do cảnh báo. |
| Format similarity | Mức độ giáo án AI giống mẫu chuẩn về heading, thứ tự section, trường bắt buộc, bảng hoạt động, phần đánh giá và học liệu. |
| RAG | Retrieval-Augmented Generation: truy xuất nguồn liên quan trước khi LLM sinh nội dung. |
| Time-to-first-draft | Thời gian từ lúc giáo viên submit input đến khi hệ thống hiển thị bản nháp đầu tiên. |
| Draft/Approved | Draft là nội dung AI tạo/chưa duyệt; Approved là nội dung đã được giáo viên xác nhận. |
| Auth/User Accounts | Cơ chế đăng nhập, quản lý tài khoản, owner và quyền truy cập tài liệu/project/output. |
| CV 5512 | Công văn 5512/BGDĐT-GDTrH — quy định khung cấu trúc kế hoạch bài dạy (giáo án) dùng làm mẫu chuẩn. |
| OCR / Vision LLM | Trích xuất text từ ảnh SGK bằng LLM có khả năng đọc ảnh; cần giáo viên duyệt lại text trước khi gen. |
| Few-shot exemplar | 1–2 giáo án mẫu chất lượng cao đưa vào prompt làm ví dụ phong cách, không phải nội dung để chèn vào output. |
| PhET | Bộ mô phỏng khoa học miễn phí (phet.colorado.edu), có tiếng Việt; dùng cho mô phỏng thí nghiệm Hóa. |
| Safety gate | Cơ chế chặn: bài có thí nghiệm/hóa chất mà thiếu ghi chú an toàn → checklist fail bắt buộc. |

## Phụ lục D — 13 tiêu chí Quality Checklist (FR-06a, môn Hóa)

Rule-based, mỗi tiêu chí trả pass/warn/fail + evidence + gợi ý sửa. Cột "Nhóm" cho biết module nào sẽ được regenerate khi tiêu chí còn fail sửa được.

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

EduDraft AI nên được triển khai như một workflow product có kiểm soát, tập trung vào bản nháp chất lượng, có căn cứ, đúng format mẫu và dễ chỉnh sửa. Điểm khác biệt cốt lõi không phải chỉ là sinh nội dung nhanh, mà là sinh nội dung có nguồn, bám chương trình, có checklist evidence, có rubric/template alignment và đo được hiệu quả trong quy trình soạn bài thật của giáo viên Hóa học.
