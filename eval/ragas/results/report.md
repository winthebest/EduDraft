# RAGAS Quality Metrics — EduDraft AI

> 10 câu hỏi Hóa 10 (6 câu chuẩn + 4 ca khó: ngữ cảnh thiếu · distractor đứng đầu · buộc suy luận ngoài ngữ cảnh) · giám khảo **qwen3-max (judge, temp=0)** · tự viết (không dùng thư viện ragas). Tái lập: `python -m eval.ragas_eval`.

| Metric | Score | Benchmark | Đạt |
|---|---:|---:|:--:|
| Faithfulness (độ trung thực) | **0.86** | > 0.70 | ✅ |
| Answer Relevance (độ liên quan) | **0.90** | > 0.70 | ✅ |
| Context Precision (ưu tiên đúng) | **0.86** | > 0.60 | ✅ |
| Context Recall (đủ ngữ cảnh) | **0.83** | > 0.60 | ✅ |

## Chi tiết từng câu

| Câu hỏi | Faith | Rel | CtxP | CtxR |
|---|---:|---:|---:|---:|
| Nguyên tử được cấu tạo từ những loại hạt nào và … | 1.00 | 1.00 | 1.00 | 1.00 |
| Trong một chu kì, bán kính nguyên tử biến đổi th… | 1.00 | 1.00 | 1.00 | 1.00 |
| Liên kết ion được hình thành như thế nào?… | 1.00 | 1.00 | 1.00 | 1.00 |
| Phản ứng oxi hóa - khử là gì?… | 1.00 | 1.00 | 1.00 | 1.00 |
| Độ âm điện là gì và nó biến đổi ra sao trong một… | 1.00 | 1.00 | 1.00 | 1.00 |
| Đồng vị là gì?… | 1.00 | 1.00 | 1.00 | 1.00 |
| Cấu hình electron của nguyên tử natri (Z=11) là … | 0.40 | 1.00 | 1.00 | 0.67 |
| Phản ứng oxi hóa - khử đặc trưng bởi điều gì?… | 1.00 | 1.00 | 0.58 | 1.00 |
| So sánh tính kim loại của Na và Mg trong cùng ch… | 0.25 | 1.00 | 1.00 | 0.67 |
| Nêu các ứng dụng của phản ứng oxi hóa - khử tron… | 1.00 | 0.00 | 0.00 | 0.00 |