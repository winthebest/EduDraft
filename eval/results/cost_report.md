# Cost Report — EduDraft AI

> Ước tính **chi phí vận hành / user / tháng** dựa trên usage giả định + số đo thực tế.
> Nguồn số: bảng giá `src/services/pricing.py`, cơ cấu chi phí `docs/reference/FLOW_LLM_COST.md`, và
> cost/generation **đo thực** bằng `evidences/eval_metrics.py`.
> Mọi con số là **ước tính** (giá công bố + mẫu đo nhỏ) — tinh chỉnh lại khi có hóa đơn thật.

---

## 1. Giả định usage

```text
Provider LLM:   Alibaba Qwen (qwen-max cho core, qwen-plus/turbo cho học liệu/quiz).
1 "giáo án" =   1 lượt sinh (/generate hoặc flow) + 1 lượt kiểm tra chất lượng (LLM judge)
                + ~2 lượt chỉnh nhỏ (sinh lại field / phiếu).
Mức dùng:       Giáo viên thường ~10–20 giáo án/tháng.
Quy mô đầu:     ~100 user/tháng.
RAG:            Chỉ khi user upload tài liệu nguồn; embed 1 lần/project (Voyage), query nhỏ.
OCR:            Azure Document Intelligence gói Free F0 (chỉ khi nạp PDF scan).
```

## 2. Đơn giá LLM (USD / 1.000 token — `pricing.py`)

| Model | Input | Output | Dùng cho |
|---|---:|---:|---|
| qwen-max | 0.0016 | 0.0064 | Core giáo án (Call 1), LLM judge |
| qwen-plus | 0.0004 | 0.0012 | Học liệu / quiz |
| qwen-turbo | 0.00005 | 0.0002 | Tác vụ nhẹ (phân loại) |

## 3. Chi phí mỗi giáo án (LLM)

| Thành phần | Model | Chi phí ước tính | Ghi chú |
|---|---|---:|---|
| Sinh giáo án (`/generate`) | qwen-max + plus | **$0.0242** | **Đo thực** (mẫu 2 lượt, `eval_metrics.py`) |
| Kiểm tra chất lượng (judge) | qwen-max | ~$0.006 | 1 call chấm draft |
| 2 lượt chỉnh nhỏ (field/phiếu) | qwen-plus | ~$0.004 | sinh lại lẻ |
| **Tổng / giáo án (đầy đủ)** | | **≈ $0.034** | làm tròn $0.035 |
| Embedding RAG (nếu có upload) | Voyage | < $0.001 | embed 1 lần/project, query nhỏ |

> Lưu ý: flow từng bước thường **rẻ hơn** one-shot (chỉ 1 call Pro nhẹ, phần nặng đẩy sang
> model rẻ) — xem `docs/reference/FLOW_LLM_COST.md §D`. Lấy $0.035/giáo án làm mốc thận trọng.

## 4. Chi phí / user / tháng

```text
Cost/user/tháng = Cost/giáo án × Số giáo án/user/tháng
```

| Kịch bản | Giáo án/tháng | LLM cost/user/tháng |
|---|---:|---:|
| Nhẹ | 10 | ~$0.35 |
| Trung bình | 15 | ~$0.53 |
| Nặng | 20 | **~$0.70** |

## 5. Hạ tầng cố định / tháng

| Thành phần | Gói hiện tại | Chi phí | Khi scale (gói trả phí) |
|---|---|---:|---:|
| Backend (Render) | Free | $0 | Starter ~$7/mo |
| Frontend (Vercel) | Free (Hobby) | $0 | Pro ~$20/mo |
| Database + pgvector (Supabase) | Free | $0 | Pro ~$25/mo |
| Embedding (Voyage) | Free credits | ~$0 | theo token |
| OCR (Azure DI) | Free F0 | $0 | theo trang |
| **Tổng hạ tầng** | | **$0** | **~$52/mo** |

## 6. Tổng hợp theo quy mô

Giả định trung bình **$0.70 LLM / user / tháng** (kịch bản nặng, 20 giáo án):

| Quy mô | LLM/tháng | Hạ tầng/tháng | Tổng/tháng | Cost / user / tháng |
|---|---:|---:|---:|---:|
| 100 user (đầu, free infra) | $70 | $0 | **$70** | **~$0.70** |
| 1.000 user (paid infra) | $700 | ~$52 | **$752** | **~$0.75** |

> Chi phí **gần như tỉ lệ tuyến tính theo LLM** vì hạ tầng free tier ở giai đoạn đầu. Khi
> lên quy mô lớn, hạ tầng (~$52/mo) chia đều cho nhiều user nên cost/user gần như không đổi.

## 7. Chi phí ẩn & cách tối ưu

- **Retry 429/503**: mỗi call lỗi có thể ×2–3 lần thử (backoff) → đốt thêm token input. Đã có
  rate-limit + backoff (`rate_limit.py`, `llm.py`) để giảm; flow từng bước né 429 tốt hơn.
- **Mock fallback**: khi hết quota/lỗi key → trả nội dung mẫu (cost $0) nhưng chất lượng thấp.
- **Tối ưu**: định tuyến model theo tác vụ (core→max, học liệu→plus/turbo), cache RAG persistent
  (pgvector, embed 1 lần/project), nén prompt.

---

_Cách cập nhật số thật: chạy `evidences/eval_metrics.py --runs 20` trên production để lấy
cost/generation thực, rồi thay vào §3. Theo dõi tổng cost realtime ở Admin → Chi phí (`/admin/ai/costs`)._
