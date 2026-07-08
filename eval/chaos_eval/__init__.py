"""Chaos / Fallback Resilience Harness — bằng chứng đánh giá độ bền của EduDraft AI.

Mô phỏng OFFLINE chuỗi chịu lỗi khi gọi LLM: **cache → primary → backup → catch(mock)**
để chứng minh Agent chạy *ổn định* và *an toàn* dưới lỗi — không tốn API, tái lập được
bằng seed. Đây là harness dùng lại cho các project sau (tách rời khỏi code sản phẩm).

Luồng fail/success KHÔNG lấy từ nhãn rủi ro của từng case; tất cả điều khiển bằng
`ChaosConfig` (xác suất + random). Scenario chỉ cung cấp *query* để tạo tải.
"""

from eval.chaos_eval.config import ChaosConfig

__all__ = ["ChaosConfig"]
