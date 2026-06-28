# Evaluation Metrics — EduDraft AI (Gate 3)

> Số liệu đánh giá chứng minh Agent không chỉ **"chạy được"** mà còn **"chạy tốt"** và **"sẵn sàng thực tế"**.
> Baseline đo **thật** bằng `evidences/eval_metrics.py` — **20 lượt** `/generate` end-to-end, LLM **Qwen-max thật** (`mock rate = 0%`).
> Môi trường đo: localhost (cùng code production), tài khoản admin demo. Ngày đo: 2026-06-27.

---

## Nhóm 1 — Hiệu năng vận hành (Operational Metrics)

| Metric | Baseline (kết quả hiện tại) | Mục tiêu (Target) | Công cụ đo (Tool) |
| :--- | :--- | :--- | :--- |
| **Latency** (trung bình) | **59.9s** / giáo án | < 45s | LangSmith (tracing) + Custom Log (`usage_events`) + wall-clock |
| Latency p50 / p95 | 44.7s / 115.6s | p50 < 45s | LangSmith + Custom Log + Admin dashboard |
| **Success rate** | **100%** (20/20) | ≥ 95% | Số request HTTP 200 / tổng |
| **Cost / generation** | **$0.0378** / giáo án | < $0.03 | Custom Log (Δ `cost_month_usd` ÷ 20) — giá Qwen thật |
| Mock rate | **0%** | < 5% | `usage_events` (0% = dùng LLM thật) |

> 1 "giáo án" = nhiều LLM call (core → học liệu → quiz → LLM judge), nặng hơn 1 câu chat thông thường,
> nên mốc latency đặt ở mức sinh **cả bộ tài liệu**, không phải 1 câu trả lời.

## Nhóm 2 — Chất lượng câu trả lời (Quality Metrics)

| Metric | Baseline (kết quả hiện tại) | Mục tiêu (Target) | Công cụ đo (Tool) |
| :--- | :--- | :--- | :--- |
| **Checklist pass rate** (Accuracy) | **98.5%** | ≥ 80% | Rule-based checklist **13 tiêu chí** (`src/services/checklist.py`) |
| RAG retrieval quality | knowledge hit **3/3** · rò rỉ chéo **0** · cosine 0.58–0.71 | knowledge hit ≥ 3/3 | `eval_retrieval.py` (Voyage-4 + Chroma) |

> Checklist pass rate = trung bình tỉ lệ tiêu chí `pass` trên 13 tiêu chí, qua 20 giáo án sinh ra.
> RAG quality: xem chi tiết [`retrieval_eval_report.md`](../../evidences/evaluation/retrieval_eval_report.md).

---

## Công cụ sử dụng (Tools)

- **LangSmith** (tracing) — auto-trace LangGraph: mỗi `/generate` = 1 trace, mỗi node = 1 span; xem latency + input/output từng bước. Bật bằng 3 biến `.env` (xem README → AI Logs). *Dùng cho tracing/latency, KHÔNG dùng cho cost (LangSmith ước theo giá OpenAI, app chạy Qwen → sai).*
- **Custom Log (`usage_events`) + Admin dashboard** — track latency / **cost (giá Qwen thật)** / token / lỗi mỗi lần gọi LLM
  (xem `src/services/usage.py`, trang Admin → AI Usage / AI Errors). Chạy **song song** LangSmith, là nguồn số cost chính xác.
- **`evidences/eval_metrics.py`** — script đo tự động latency/success/cost/checklist trên N lượt `/generate`.
- **`evidences/eval_retrieval.py`** — đo chất lượng retrieval RAG thật (vai trò tương đương Ragas/DeepEval).
- **Rule-based checklist 13 tiêu chí** — chấm chất lượng giáo án tự động (mục tiêu, warm-up, an toàn thí nghiệm, thời lượng…).

## Phân tích ngắn gọn

- **Độ ổn định cao:** success rate **100%**, mock rate **0%** trên 20 lượt — Agent chạy LLM thật suốt, không lỗi, không rơi "màn hình trắng".
- **Latency:** trung vị (p50) **44.7s đạt mốc**; trung bình 59.9s và p95 115.6s bị kéo lên bởi vài lượt 100–127s. Nguyên nhân là **Qwen free tier giới hạn RPM → backoff/retry 429**, *không phải* nghẽn ở ứng dụng (đa số lượt 33–49s). Lên gói trả phí hoặc cache RAG persistent sẽ kéo p95 về dưới mốc.
- **Cost ~$0.0378/giáo án** (gồm core + học liệu + quiz + judge), nhỉnh hơn mốc $0.03 một chút; định tuyến học liệu sang `qwen-plus/turbo` và nén prompt sẽ đưa về dưới mốc. Quy ra **~$0.012/LLM call** — rất rẻ.
- **Chất lượng:** checklist pass **98.5%** cho thấy giáo án bám sát khung CV 5512, gần như không phải sửa tay.

---

_Cách tái lập số: `python evidences/eval_metrics.py --base-url <url> --email demo@edudraft.ai --password demo123 --runs 20`
(chạy môi trường có API key thật để `mock rate ≈ 0`). Theo dõi realtime ở Admin → Bảng điều hành._
