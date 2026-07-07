# Quality Evaluation — Tổng quan (Overview)

> Chấm chất lượng giáo án + học liệu **sau khi sinh**: rule-based (checklist 13 tiêu chí 5512) cho lỗi rõ ràng + LLM judge 3 trục (tư vấn) + **review_flags** rọi chỗ cần giáo viên rà. Không thẩm định đúng/sai thay giáo viên.

**Nguồn code:** `src/services/checklist.py` · `src/services/evaluator.py` · `src/services/chem.py`

---

## Tóm tắt (Executive Summary)

Một agent sinh giáo án cần **bằng chứng đã kiểm** chứ không chỉ "sinh xong". Quality Evaluation dùng hai tầng tách bạch:

- **Rule-based** (tất định) cho lỗi rõ ràng: thiếu module, quiz lệch đáp án, thời lượng lệch, thiếu lưu ý an toàn, **phương trình chưa cân bằng** (`chem.py`) → pass/warn/fail + evidence + gợi ý sửa. Fail sửa được sẽ **feed vào vòng lặp regenerate** của generator.
- **LLM judge** (ngữ nghĩa) cho việc mơ hồ (độ bám khung, tính sư phạm) — chỉ **tư vấn 3 trục**, không chặn.

Triết lý: đánh giá = **RỌI chỗ cần giáo viên rà** (review_flags), không tự phán đúng/sai chuyên môn. Rule-based + annotator gập vào judge; ràng buộc: không cần nhãn ground-truth, tối thiểu hóa LLM.

## Mục tiêu (Goals)

- **Checklist 13 tiêu chí** pass/warn/fail có evidence + gợi ý sửa.
- **Gate**: nút "Hoàn tất" khóa tới khi hết fail sửa được.
- **Self-correction**: fail sửa được → generator regenerate đúng nhóm.
- **Review flags**: rọi ô cần giáo viên rà (số liệu/đáp án/công thức) thay vì phán đúng/sai.
- **Cân bằng phương trình**: phát hiện PTHH lệch số nguyên tử.

### Non-goals

- KHÔNG thẩm định đúng/sai chuyên môn thay giáo viên.
- KHÔNG cần bộ nhãn ground-truth để chấm (chấm rule + judge on-the-fly).

## Kiến trúc: hai tầng

```
draft(giáo án) ─▶ rule_checks (evaluator) + run_checklist (checklist.py)
                    ├─ structure  (đủ module)
                    ├─ assessment (quiz khớp answer_key)
                    ├─ time       (tổng thời lượng ≈ mục tiêu)
                    ├─ placeholder(còn chỗ trống/TODO?)
                    └─ equation   (chem.py — cân bằng PTHH)
                         │ pass/warn/fail + evidence + suggestion
                         ▼
                  rule_ready? ──fail sửa được──▶ regenerate (generator loop)
                         │ đạt
                         ▼
                  judge (LLM, 3 trục, tư vấn) + review_flags (rọi ô cần rà)
```

## 13 tiêu chí checklist (`run_checklist`)

Mục tiêu (3 phần) · warm-up · tiến trình ≥ số hoạt động · kiến thức trọng tâm · quiz (số câu) · **answer_key phủ hết câu** · phân hóa · BTVN · **thời lượng** (chênh ≤5') · **an toàn thí nghiệm** (nếu là bài thí nghiệm) · **phương trình cân bằng** · gợi ý slide · placeholder sạch. Mỗi tiêu chí: `{key, status(pass|warn|fail), message, evidence, suggestion}`.

`fixable_groups` / `has_fixable_fail` → nhóm nào fail-sửa-được để generator regenerate.

## Review flags (tầng 3 — rọi chỗ cần rà)

`_flag(target, kind, severity, message, snippet)` — kind ∈ {pthh, so_lieu, an_toan, dieu_kien, kien_thuc, dap_an}. Vd: câu quiz thiếu đáp án → `high`; câu có số liệu/tính toán → `med` (nên soát đáp án). Đây là **gợi ý rà**, không phải phán sai.

## Cân bằng phương trình (`evaluator._equation_*`, `chem.py`)

`_atom_counts`/`_side_counts` đếm nguyên tử 2 vế; `_equation_unbalanced(eq)` → True/False/None (None = không chắc, không phạt). Fail → flag `pthh` để giáo viên soát.

## LLM judge (3 trục, tư vấn)

`judge(content, context, sources)` chấm 3 trục ngữ nghĩa (vd bám khung / sư phạm / grounding), trả `soft` verdict (không chặn). `_normalize_judge` chuẩn hóa; `_empty_soft` khi mock.

## Guardrails

- Rule-based chặn CỨNG lỗi rõ (fail = khóa Hoàn tất); LLM chỉ tư vấn.
- Không cần nhãn ngoài; judge dùng chính draft + sources.
- Mọi flag có evidence/snippet để giáo viên truy vết.

## Đo lường

Checklist pass rate baseline ~98.5% (20 giáo án). Xem [`eval/results/`](../../../eval/results/).

## Identified Gaps — Defer post-MVP

- Cân bằng PTHH mới đếm nguyên tử cơ bản; ion/điều kiện phản ứng chưa xét sâu.
- Tinh chỉnh ngưỡng severity của review_flags theo phản hồi giáo viên.
- Judge 3 trục chưa định tuyến model rẻ riêng.

## CHANGELOG

### v2.0
- Thêm tầng 3 **review_flags** (rọi chỗ rà) tách khỏi pass/fail.
- Cân bằng phương trình vào checklist + flag `pthh`.

### v1.0
- Checklist 13 tiêu chí rule-based + LLM judge 3 trục.
