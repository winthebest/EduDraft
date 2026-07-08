# PLAN_2.0.md — Quality Evaluation

> Kế hoạch triển khai chấm chất lượng 2 tầng + review flags. Spec: [`quality-evaluation_SPEC_2.0.md`](quality-evaluation_SPEC_2.0.md).

## 1. Tech Stack

| Thành phần | Lựa chọn | Ghi chú |
|---|---|---|
| Rule-based | Python thuần (regex, đếm nguyên tử) | tất định, không tốn LLM |
| Cân bằng PTHH | `services/chem.py` | đếm nguyên tử 2 vế |
| LLM judge | `services/llm.call_json` | 3 trục, tư vấn (soft) |
| Gate/loop | tích hợp generator graph | fail sửa được → regenerate |

## 2. Environment Variables

```bash
# Dùng chung LLM (OPENAI_API_KEY...); judge có mock khi không key
MAX_REGENERATE=2        # số vòng regenerate theo checklist (ở generator)
```

## 3. Contract Changes

- Checklist item: `{ key, status: pass|warn|fail, message, evidence, suggestion }`.
- Review flag: `{ target, kind: pthh|so_lieu|an_toan|dieu_kien|kien_thuc|dap_an, severity: high|med|low, message, snippet }`.
- Judge: `soft` verdict 3 trục (không chặn).

## 4. Project Structure

```
src/services/
├── checklist.py    # run_checklist (13 tiêu chí), fixable_groups, has_fixable_fail,
│                   #   lesson_needs_experiment, total_duration, objectives_list
├── evaluator.py    # rule_checks (structure/assessment/time/placeholder/equation),
│                   #   rule_ready, judge (LLM 3 trục), review flags (_flag)
└── chem.py         # cân bằng phương trình (đếm nguyên tử)
```

## 5. Điểm tích hợp

- `checklist_node` (generator graph) gọi `run_checklist` → `decision_after_checklist` quyết regen.
- API trả `checklist` + `review_flags` cho Editor (QualityPanel) hiển thị pass/warn/fail + ô cần rà.
- Nút "Hoàn tất" khóa khi `has_fixable_fail`.

## 6. Implementation Phases

### Phase 1 — Checklist rule-based 13 tiêu chí
`run_checklist` từng tiêu chí → `_item(status, evidence, suggestion)`; `total_duration`, `objectives_list`.

### Phase 2 — Gate + self-correction
`fixable_groups`/`has_fixable_fail` → generator regenerate đúng nhóm; khóa Hoàn tất khi còn fail.

### Phase 3 — Cân bằng phương trình
`chem.py` + `_equation_checks` (đếm nguyên tử 2 vế); lệch → fail + flag `pthh`.

### Phase 4 — LLM judge 3 trục
`judge` (soft, tư vấn) + `_normalize_judge`; `_empty_soft` khi mock.

### Phase 5 — Review flags (tầng 3)
`_flag` rọi ô cần rà theo kind/severity (đáp án thiếu = high; số liệu = med…).

## 7. Key Dependencies

```
# Không thêm dependency mới — regex/đếm thuần + LLM dùng chung stack
```

## 8. Rủi ro & Giải pháp

| Rủi ro | Giải pháp |
|---|---|
| Rule quá gắt → chặn nhầm giáo án tốt | tách warn (không chặn) khỏi fail; chỉ fail-sửa-được mới loop |
| Cân bằng PTHH sai (ion/điều kiện) | trả `None` khi không chắc → KHÔNG phạt, chỉ flag để rà |
| LLM judge chặn nhầm | judge chỉ **tư vấn** (soft), không gate |
| Vòng regenerate lặp | cap `MAX_REGENERATE`; chỉ regen nhóm fail-sửa-được |

## 9. Milestones

- **M1** — Checklist 13 tiêu chí + evidence/suggestion.
- **M2** — Gate + self-correction loop.
- **M3** — Cân bằng PTHH + flag pthh.
- **M4** — LLM judge 3 trục + review_flags tầng 3.

## CHANGELOG

### v2.0 — review_flags tầng 3 + cân bằng PTHH vào checklist
### v1.0 — checklist 13 tiêu chí + judge 3 trục
