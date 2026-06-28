# LLM Judge — Thẩm định giáo án sinh ra

Tài liệu mô tả cách EduDraft AI **đánh giá chất lượng giáo án sau khi sinh**: dùng **LLM làm
giám khảo (LLM-as-a-judge)** chấm điểm theo các trục chất lượng, kết hợp với một lớp kiểm tra
rule-based tất định. Code: [`src/services/evaluator.py`](../../src/services/evaluator.py).

> ⚠️ Phân biệt với **checklist 13 tiêu chí** (`src/services/checklist.py`): checklist chạy
> *trong vòng lặp sinh* (LangGraph regen). Còn **evaluator** ở đây là bước **"Kiểm tra"** sau khi
> đã có giáo án — gồm rule gate + **LLM judge**.

---

## 1. Hai tầng đánh giá

Hàm `evaluate(content, context, sources)` trả về `{ready, checks, soft}`:

| Tầng | Hàm | Cơ chế | Có chặn không? |
|---|---|---|---|
| **Rule checks** | `rule_checks()` | Tất định (không LLM), mỗi mục `pass/warn/fail` | ✅ **Chặn**: còn `fail` → `ready=False` → khóa Hoàn tất/Xuất |
| **LLM judge** | `judge()` | LLM chấm 1–5 theo 3 trục mềm | ❌ **Chỉ tư vấn** — không chặn |

`ready = không còn check nào "fail"`. Triết lý: **gate cứng phải AN TOÀN** — chỉ `fail` khi
chắc chắn (thiếu mục bắt buộc, quiz lệch đáp án, thời lượng = 0). Việc mơ hồ (đúng/sai chuyên
môn, cân bằng phương trình) để mức `warn` hoặc nhường cho **LLM judge**, tránh chặn nhầm giáo
án vốn đúng.

---

## 2. LLM Judge — chấm trên 3 trục

`judge()` gọi LLM (model **"Pro"** = `resolved_generator_model`, vd `qwen-max`/`qwen-plus`) với
vai trò *"chuyên gia thẩm định giáo án Hóa học THPT theo Công văn 5512"*. Mỗi trục cho **điểm
1–5** (5 tốt nhất) kèm **lý do ngắn** và **tối đa 3 vấn đề cụ thể**.

| Trục (`id`) | Nhãn | Trọng số | Chấm cái gì |
|---|---|---:|---|
| `alignment` | Bám mục tiêu | **0.3** | Mục tiêu ↔ hoạt động ↔ sản phẩm ↔ câu hỏi đánh giá có **nhất quán** không |
| `subject_accuracy` | Đúng chuyên môn & an toàn | **0.4** | Kiến thức, phương trình, hiện tượng, **an toàn hóa học** có **ĐÚNG** không |
| `sgk_grounding` | Bám SGK / chống bịa | **0.3** | Nội dung có **bám tài liệu nguồn** (SGK đã truy hồi), **không bịa** trái nguồn không |

> Trục `subject_accuracy` có trọng số cao nhất (0.4) vì đúng chuyên môn + an toàn là quan trọng
> nhất với môn Hóa.

### Điểm tổng (overall)
Trung bình **có trọng số** các trục chấm được:

```
overall = Σ(weight × score) / Σ(weight)      (làm tròn 2 chữ số)
```

- Trục nào LLM trả điểm không hợp lệ → **bỏ qua** (không tính vào tổng), không làm hỏng kết quả.
- Điểm mỗi trục được **kẹp về [1, 5]** trước khi tính (chống LLM trả ngoài thang).
- Không có trục nào hợp lệ → `overall = None`.

---

## 3. Judge nhận đầu vào gì (prompt)

`_judge_prompt()` ghép 3 phần:

1. **Thông tin bài:** lớp, chủ đề/tên bài, số tiết.
2. **Tài liệu nguồn (SGK đã truy hồi qua RAG):** tối đa 6 chunk (mỗi chunk ~500 ký tự). Nếu
   **không có nguồn** → ghi rõ *"bỏ qua trục bám SGK hoặc chấm trung lập"* (không phạt oan trục
   `sgk_grounding`).
3. **Giáo án cần thẩm định (JSON rút gọn):** overview, objectives, materials, safety_notes,
   chemical_equations, procedure (mục tiêu/nội dung/sản phẩm/tổ chức), differentiation, quiz, answer_key.

LLM bắt buộc trả **DUY NHẤT 1 JSON**:
```json
{"axes":[
  {"id":"alignment","score":4,"rationale":"...","issues":["..."]},
  {"id":"subject_accuracy","score":5,"rationale":"...","issues":[]},
  {"id":"sgk_grounding","score":3,"rationale":"...","issues":["...","..."]}
]}
```

---

## 4. Tính an toàn & fallback

- **Judge KHÔNG chặn**: dù điểm thấp, giáo viên vẫn Hoàn tất được — judge chỉ **gợi ý cải thiện**.
- **Chưa có API key thật** hoặc **LLM lỗi** → `judge()` trả rỗng `{overall: None, axes: [], used_mock: True}`
  (không bịa điểm). Bước đánh giá vẫn chạy nhờ lớp rule-based.
- Judge gọi qua `call_json` nên hưởng chung **retry + backoff 429/503** của `llm.py`.

---

## 5. Lớp rule-based (gate cứng) — để đối chiếu

Các check tất định (`rule_checks`) gom từ nhiều nhóm:

| Nhóm | Check | Mức khi lỗi |
|---|---|---|
| Cấu trúc | Mục tiêu (I) | **fail** nếu thiếu |
| | Mục tiêu đủ 3 phần (kiến thức/năng lực/phẩm chất) | warn |
| | Thiết bị & học liệu (II) | warn |
| | Tiến trình (III) | **fail** nếu thiếu |
| | Hoạt động đủ a) Mục tiêu b) Nội dung c) Sản phẩm | **fail** nếu thiếu |
| | d) Tổ chức thực hiện | warn |
| Thời lượng | Tổng phút khớp tiết | **fail** nếu = 0; warn nếu lệch > 5 phút |
| | Phụ thuộc Internet (video/link) | warn |
| Đánh giá | Quiz khớp đáp án (≥2 lựa chọn + có đáp án theo id) | **fail** nếu lệch; warn nếu chưa có quiz |
| Chuyên môn | Cân bằng phương trình (best-effort) | warn (có thể nhầm — chỉ nhắc) |
| Hoàn thiện | Không còn `TODO/TBD/placeholder/xxx/lorem ipsum` | **fail** nếu còn |

→ Chỉ các mục **fail** mới chặn `ready`. `warn` chỉ hiển thị nhắc nhở.

---

## 6. Tóm tắt

- **Rule checks** = lưới an toàn tất định, **chặn** xuất bản khi thiếu mục bắt buộc/lỗi rõ ràng.
- **LLM judge** = thẩm định mềm theo **3 trục** (bám mục tiêu 0.3 · đúng chuyên môn & an toàn 0.4 ·
  bám SGK 0.3), điểm **1–5**, tổng có trọng số, **chỉ tư vấn**, có nguồn SGK làm căn cứ chống bịa.
- Hai lớp bổ trợ nhau: rule bắt lỗi *cứng*, judge bắt lỗi *ngữ nghĩa* mà rule không thấy được.
