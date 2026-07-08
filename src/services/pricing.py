"""Ước tính chi phí LLM theo model (USD).

Giá khớp theo SUBSTRING tên model -> 1 bảng phủ Qwen/OpenAI/Gemini. Số liệu là GIÁ CÔNG BỐ
ƯỚC TÍNH (USD / 1K token), có thể lệch theo vùng/đợt khuyến mãi — chỉnh lại khi có hóa đơn
thật. Model không khớp -> dùng _DEFAULT.
"""

from __future__ import annotations

# (giá_input, giá_output) USD trên mỗi 1.000 token.
_PRICING_PER_1K: dict[str, tuple[float, float]] = {
    # Alibaba Qwen / DashScope (provider hiện tại)
    "qwen-max": (0.0016, 0.0064),
    "qwen-plus": (0.0004, 0.0012),
    "qwen-turbo": (0.00005, 0.0002),
    # OpenAI
    "gpt-4o-mini": (0.00015, 0.0006),
    "gpt-4o": (0.0025, 0.01),
    # Google Gemini
    "gemini-2.5-pro": (0.00125, 0.01),
    "gemini-2.5-flash": (0.00015, 0.0006),
}
_DEFAULT: tuple[float, float] = (0.0005, 0.0015)


def price_for(model: str) -> tuple[float, float]:
    """(giá_in, giá_out) USD/1K token cho model; khớp theo substring, fallback _DEFAULT."""
    m = (model or "").lower()
    for key, rates in _PRICING_PER_1K.items():
        if key in m:
            return rates
    return _DEFAULT


def all_pricing() -> tuple[dict[str, tuple[float, float]], tuple[float, float]]:
    """Toàn bộ bảng giá + giá mặc định (cho trang Cài đặt)."""
    return dict(_PRICING_PER_1K), _DEFAULT


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    """Chi phí ước tính 1 lượt gọi LLM theo số token in/out và đơn giá của model."""
    price_in, price_out = price_for(model)
    return (input_tokens / 1000) * price_in + (output_tokens / 1000) * price_out
