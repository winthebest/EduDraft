# 📁 eval — Bằng chứng đánh giá EduDraft AI

Thư mục **duy nhất** chứa toàn bộ bằng chứng cho Deliverable #10 (Evaluation Evidence).
Các báo cáo tổng hợp nằm trong [`results/`](results/); code đo & dữ liệu thô ở các thư mục con.

## Cấu trúc

| Đường dẫn | Nội dung |
|---|---|
| [`results/report.md`](results/report.md) | **Báo cáo tổng hợp** — metrics · test results · user feedback · demo |
| [`results/eval_metrics_report.md`](results/eval_metrics_report.md) | Báo cáo metrics đầy đủ: bộ khung · baseline so sánh · chi tiết có công thức · guardrail · tóm tắt |
| [`results/cost_report.md`](results/cost_report.md) | Ước tính chi phí LLM / user / tháng |
| [`results/guardrails.md`](results/guardrails.md) | Guardrails 4 lớp (input · giữa bước · tool · output) |
| [`results/retrieval_eval_report.md`](results/retrieval_eval_report.md) | Đo retrieval RAG thật (knowledge hit · rò rỉ chéo) |
| [`EVAL_EVIDENCES.md`](EVAL_EVIDENCES.md) | 5 test case thủ công (TC-01…05) + screenshot |
| [`chaos_eval/`](chaos_eval/) | **Harness độ bền** — mô phỏng fallback + privacy guard + Artifact HTML |
| [`ragas/results/`](ragas/results/) | Kết quả 4 chỉ số RAGAS |
| [`screenshots/`](screenshots/) | Ảnh bằng chứng UI |
| `coverage.json` | Dữ liệu coverage thô (`pytest --cov`) |

## Scripts đo (tái lập số)

```bash
python -m eval.chaos_eval.run          # độ bền: fallback + privacy (offline, no Redis)
python -m eval.ragas_eval               # 4 chỉ số RAGAS (LLM-judge, temp=0)
python eval/eval_metrics.py --runs 20   # latency · success · cost · checklist (cần production)
python -m eval.eval_retrieval           # retrieval RAG thật (cần VOYAGE_API_KEY)
APP_ENV=test pytest --cov=src --cov-report=term-missing   # coverage 85% · 288 passed
```

## Kết quả nổi bật

| Nhóm | Số đo |
|---|---|
| Vận hành | latency p50 44.7s · success 100% · mock 0% |
| Chất lượng | checklist 98.5% · RAGAS faith 0.86 / rel 0.90 / ctx-P 0.86 / ctx-R 0.83 |
| Độ bền | availability 100% khi fallback · 14 lỗi 500 ngăn được |
| An toàn | privacy block 100% · guardrails 4 lớp |
| Test | coverage **85%** · 288 passed / 5 skipped |
