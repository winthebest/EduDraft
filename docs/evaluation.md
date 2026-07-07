# Evaluation — EduDraft AI

> **Deliverable #10.** Tóm tắt phương pháp đánh giá + trỏ tới evidence chi tiết.

## Phương pháp

Đánh giá 2 trục:

- **Trục A — QA hệ thống:** kiểm thử chức năng end-to-end (auth, tạo bài, OCR PDF, sinh khung/học liệu/quiz, đồng bộ, xuất Word, tổ chuyên môn) qua `tests/` (pytest) + test tay.
- **Trục B — Độ chính xác AI/RAG:** đối chiếu output LLM với ground truth (đúng môn Hóa? đúng bài? bám khung 5512?), đo qua metrics trong `eval/results/`.

## Evidence

| Hạng mục | File |
|----------|------|
| Báo cáo tổng hợp | [`../eval/results/report.md`](../eval/results/report.md) |
| Metrics đánh giá (gồm RAGAS) | [`../eval/results/eval_metrics_report.md`](../eval/results/eval_metrics_report.md) |
| Chi phí LLM | [`../eval/results/cost_report.md`](../eval/results/cost_report.md) |
| Guardrails / an toàn | [`../eval/results/guardrails.md`](../eval/results/guardrails.md) |
| Độ bền & fallback (chaos harness) | [`../eval/chaos_eval/`](../eval/chaos_eval/) |
| Scripts + evidence tay + screenshots | [`../eval/`](../eval/) |
| Test tự động | [`../tests/`](../tests/) |

## Cách chạy lại

```bash
# Test tự động
pytest tests/ -v

# Lint
ruff check src/ tests/
```
