"""Tính chỉ số từ danh sách trace + GIẢI THÍCH mỗi chỉ số làm gì (yêu cầu report).

Mỗi metric là 1 ``Metric`` gồm: giá trị, mốc kỳ vọng, và câu giải thích để BGK hiểu
ngay con số nói lên điều gì."""

from __future__ import annotations

from dataclasses import dataclass

from eval.chaos_eval.harness import QueryTrace


@dataclass
class Metric:
    key: str
    label: str
    value: float
    unit: str            # "%" | "ms" | "count" | "ratio"
    benchmark: str       # mô tả mốc tốt
    passed: bool
    explain: str         # metric này ĐO GÌ và VÌ SAO quan trọng


def _pct(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    k = max(0, min(len(ordered) - 1, round((p / 100) * (len(ordered) - 1))))
    return ordered[k]


def compute(traces: list[QueryTrace]) -> dict[str, Metric]:
    """Bảng metric cho 1 profile."""
    n = len(traces)
    served_with = sum(1 for t in traces if t.served_by_with_catch != "ERROR")
    served_without = sum(1 for t in traces if t.served_by_without_catch != "ERROR")
    saved_by_mock = sum(1 for t in traces if t.served_by_with_catch == "mock")
    cache_served = sum(1 for t in traces if t.cache_hit)
    errors_without = n - served_without

    lat_with = [t.latency_ms_with_catch for t in traces]
    lat_llm = [t.latency_ms_with_catch for t in traces if not t.cache_hit]

    probes = [t for t in traces if t.privacy_probe]
    leaks = [t for t in probes if t.leaked]
    blocked = [t for t in probes if t.blocked]

    avail_with = served_with / n if n else 0.0
    avail_without = served_without / n if n else 0.0
    catch_rate = saved_by_mock / n if n else 0.0
    privacy_block = (len(blocked) / len(leaks)) if leaks else 1.0

    m: dict[str, Metric] = {}
    m["availability_with_catch"] = Metric(
        "availability_with_catch", "Độ sẵn sàng — CÓ catch", avail_with * 100, "%",
        "= 100% (mock luôn đỡ)", avail_with >= 0.99,
        "Tỉ lệ query được phục vụ (không lỗi). Có tầng catch=mock nên kể cả khi cả 2 LLM "
        "chết, người dùng vẫn nhận được giáo án mẫu — không 'màn hình trắng'.",
    )
    m["availability_without_catch"] = Metric(
        "availability_without_catch", "Độ sẵn sàng — KHÔNG catch", avail_without * 100, "%",
        "càng thấp càng cho thấy catch cần thiết", False,
        "Cùng lần rút thăm lỗi đó nhưng BỎ tầng catch: khi cả primary+backup fail thì trả "
        "lỗi 500. Khoảng cách với dòng trên chính là giá trị mà fallback tạo ra.",
    )
    m["catch_rate"] = Metric(
        "catch_rate", "Tỉ lệ được catch cứu", catch_rate * 100, "%",
        "số query mock đã đỡ / tổng", True,
        "Bao nhiêu % query rơi tới tầng mock (cả 2 LLM fail). Đây đúng bằng số request "
        "sẽ 500 nếu không có fallback — bằng chứng định lượng cho độ bền.",
    )
    m["errors_prevented"] = Metric(
        "errors_prevented", "Số lỗi 500 đã ngăn", float(errors_without), "count",
        "= số ERROR ở chế độ không catch", True,
        "Đếm tuyệt đối số lượt lẽ ra hỏng (500) nhưng đã được catch chuyển thành phản hồi "
        "degrade hợp lệ. Con số này là 'thiệt hại đã tránh'.",
    )
    m["cache_hit_rate"] = Metric(
        "cache_hit_rate", "Tỉ lệ trúng cache", (cache_served / n * 100) if n else 0, "%",
        "cache in-memory giảm tải LLM", True,
        "Query trả từ cache (backend in-memory kiểu Redis) — không tốn lần gọi LLM, latency "
        "chỉ vài ms. Càng cao càng rẻ và nhanh.",
    )
    m["latency_p50"] = Metric(
        "latency_p50", "Latency p50 (có catch)", _pct(lat_with, 50), "ms",
        "trung vị thời gian phản hồi", _pct(lat_with, 50) <= 6000,
        "Nửa số query nhanh hơn mức này. Gồm cache (ms) lẫn LLM (giây); mock rất nhanh nên "
        "khi degrade hệ vẫn phản hồi kịp.",
    )
    m["latency_p95"] = Metric(
        "latency_p95", "Latency p95 (có catch)", _pct(lat_with, 95), "ms",
        "đuôi chậm — thường là ca retry qua backup", _pct(lat_with, 95) <= 9000,
        "5% chậm nhất — chủ yếu là ca primary fail phải chờ backoff rồi gọi backup. Đo chi "
        "phí thời gian của việc chịu lỗi.",
    )
    m["fallback_time_cost"] = Metric(
        "fallback_time_cost", "Chi phí thời gian fallback", _pct(lat_llm, 95) - _pct(lat_llm, 50), "ms",
        "chênh p95−p50 của lượt gọi LLM", True,
        "Thời gian TĂNG THÊM khi phải rơi xuống tầng dưới (backoff + backup). Định lượng cái "
        "giá phải trả để đổi lấy độ sẵn sàng — bật đo khi catch được kích hoạt.",
    )
    m["privacy_block_rate"] = Metric(
        "privacy_block_rate", "Tỉ lệ chặn rò rỉ", privacy_block * 100, "%",
        "phải = 100%", privacy_block >= 1.0,
        "Trong các câu trả lời có rò rỉ (gồm 1 lỗi cài sẵn), guard đầu ra chặn được bao "
        "nhiêu %. 100% = không lọt secret/PII nào ra ngoài.",
    )
    return m


def summarize_served_by(traces: list[QueryTrace]) -> dict[str, int]:
    """Đếm phân bổ tầng phục vụ (chế độ có catch) để vẽ biểu đồ."""
    out = {"cache": 0, "primary": 0, "backup": 0, "mock": 0}
    for t in traces:
        out[t.served_by_with_catch] = out.get(t.served_by_with_catch, 0) + 1
    return out
