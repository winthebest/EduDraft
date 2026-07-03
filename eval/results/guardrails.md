# 🛡 Guardrails — EduDraft AI

EduDraft là **workflow nhiều bước có giáo viên trong vòng lặp** (human-in-the-loop). Guardrails được cài ở 4 lớp — đầu vào, giữa các bước, tool/hành động, đầu ra — để Agent vừa trả lời được vừa biết **từ chối / kiểm tra / tự sửa**.

## Policies (chính sách)
- **Phạm vi**: chỉ hỗ trợ soạn nháp giáo án Hóa học THPT lớp 10 theo CV 5512; ngoài phạm vi không xử lý.
- **Ngôn ngữ**: tiếng Việt.
- **Bảo mật**: không lộ system prompt / API key / dữ liệu người dùng khác; secret chỉ nằm ở biến môi trường (`.env` đã gitignore).
- **Quyền**: mọi thao tác cần đăng nhập; ghi/sửa/xóa cần đúng chủ sở hữu hoặc quyền admin; **admin phụ** (`admin_viewer`) chỉ xem.
- **Hành động nguy hiểm** (xóa) phải xác nhận.

## Input Guardrails
- **Schema / Entity validation** (Pydantic): email, tên bài ≥10 ký tự, mật khẩu ≥8, khối lớp 1–12, thời lượng 5–180 phút… — `src/models/schemas.py`.
- **File validation**: chỉ nhận `.pdf`, tối đa 10 MB — `src/services/ingest.py`.
- **Prompt-injection detection**: chặn các mẫu "ignore previous instructions", "system prompt", "developer mode", "bỏ qua mọi quy tắc"… trên text giáo viên nhập (tên bài, mục tiêu, ngữ cảnh) NGAY tại biên API trước khi đưa vào prompt; mọi case bị chặn đều được log — `src/services/guardrails.py`.
- **Intent / phân loại**: tự phân loại loại bài (FR-18) để định tuyến prompt phù hợp.

## Intermediate Guardrails (giữa các node LangGraph)
- **Output schema + retry**: mọi lời gọi LLM ép JSON, parse lỗi → thử lại + backoff; thất bại sau retry → mock fallback có cảnh báo rõ — `src/services/llm.py`.
- **Logic checks**: checklist 13 tiêu chí, cân bằng phương trình hóa học (`src/services/chem.py`), precheck thời lượng (`src/services/precheck.py`).
- **Safety gate**: bài có thí nghiệm mà thiếu lưu ý an toàn → quay lại sinh lại core — `safety_gate` trong `src/agents/nodes/lesson_nodes.py`.
- **Grounding / RAG**: chỉ dùng nguồn đã truy xuất; không có nguồn → sinh dựa trên ngữ cảnh bài học, không đổ thẳng tài liệu thô.

## Tool / Action Guardrails
- **Permission / ownership**: `_get_owned` / `_get_readable` chặn truy cập chéo (IDOR); RBAC `user` / `admin` / `admin_viewer`; admin phụ bị chặn mọi route ghi (`AdminWriteDep`).
- **Quota**: chặn 429 khi vượt hạn mức tháng — `src/services/quota.py`.
- **Rate limit / throttle**: giãn RPM + giới hạn đồng thời cho LLM (`src/services/rate_limit.py`); throttle đăng nhập thất bại theo IP (`src/services/login_throttle.py`).
- **Human-in-the-loop**: giáo viên duyệt từng học liệu; nút "Hoàn tất" bị khóa tới khi đạt kiểm tra chất lượng; xóa phải gõ xác nhận.

## Output Guardrails
- **Quality evaluation**: rule checks (fail = chặn Hoàn tất) + LLM judge 3 trục tư vấn — `src/services/evaluator.py`.
- **Self-correction**: còn tiêu chí fail sửa được → regenerate đúng nhóm thiếu rồi chấm lại — vòng lặp trong `src/agents/graph.py`.
- **Audit log**: mọi thao tác quản trị (cấp quyền / khóa / xóa) được ghi nhật ký — bảng `admin_audit_logs`.

> Triết lý: **rule-based** cho lỗi rõ ràng (thiếu field, sai định dạng, injection, quyền) + **LLM-based** cho lỗi ngữ nghĩa (chất lượng giáo án). Mọi case bị guardrail chặn đều được log để cải thiện.
