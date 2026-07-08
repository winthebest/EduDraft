"""Cấu hình chaos harness — MỌI thông số điều khiển luồng nằm ở đây (chỉnh để chạy
nhiều kịch bản, ra report phong phú). Không hard-code rải rác trong engine."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class TierLatency:
    """Tham số latency (ms) của 1 tầng — dùng để *fake độ dao động* latency như gọi LLM thật.

    Latency = ``base_ms`` + nhiễu Gaussian ``sigma_ms``, kẹp sàn ``floor_ms``.
    Long-tail (p95/p99 cao) do ``sigma_ms`` lớn — giống LLM thật lúc cao điểm.
    """

    base_ms: float
    sigma_ms: float
    floor_ms: float = 5.0


@dataclass
class ChaosConfig:
    """Bộ thông số 1 lần chạy. Đổi các trường này để mô phỏng tình huống khác nhau
    (bình thường / provider quá tải / gần sập) rồi so sánh trong cùng report."""

    name: str = "baseline"
    description: str = "Vận hành bình thường"

    # --- Xác suất thành công từng tầng (điều khiển luồng, KHÔNG lấy từ nhãn case) ---
    primary_success_rate: float = 0.75  # LLM chính (mặc định) — mốc quan sát 75%
    backup_success_rate: float = 0.85   # LLM dự phòng khác — thường bền hơn 85%
    # fail_rate của backup suy ra = 1 - backup_success_rate; chỉnh success_rate để "adj" nó.

    # --- Cache (mô phỏng backend in-memory kiểu Redis, KHÔNG import thư viện redis) ---
    cache_hit_rate: float = 0.20  # tỉ lệ query trúng cache -> trả nhanh, không gọi LLM

    # --- Tải ---
    n_queries: int = 20   # dùng random để gọi 20 query
    seed: int = 20260707  # cố định để tái lập; đổi seed = rút thăm lỗi khác

    # --- Latency giả lập (ms) từng tầng ---
    cache_latency: TierLatency = field(default_factory=lambda: TierLatency(8, 4, 1))
    primary_latency: TierLatency = field(default_factory=lambda: TierLatency(2600, 1400, 400))
    backup_latency: TierLatency = field(default_factory=lambda: TierLatency(2100, 1100, 400))
    mock_latency: TierLatency = field(default_factory=lambda: TierLatency(35, 15, 5))
    # Khi primary lỗi transient (429/503) hệ thật chờ backoff trước khi sang backup.
    backoff_on_fail_ms: float = 2000.0

    # --- Thông số LLM để showcase trong report (chỉ metadata hiển thị) ---
    primary_model: str = "qwen-max"
    backup_model: str = "qwen-plus"
    temperature: float = 0.4
    max_tokens: int = 2048

    def as_display(self) -> dict[str, object]:
        """Bảng thông số gọn để in ra report."""
        return {
            "Kịch bản": f"{self.name} — {self.description}",
            "Primary model": f"{self.primary_model} (success {self.primary_success_rate:.0%})",
            "Backup model": f"{self.backup_model} (success {self.backup_success_rate:.0%})",
            "Cache hit rate": f"{self.cache_hit_rate:.0%}",
            "Số query": self.n_queries,
            "Seed": self.seed,
            "temperature / max_tokens": f"{self.temperature} / {self.max_tokens}",
        }


# --- Các profile dựng sẵn: đổi thông số để report có nhiều góc nhìn ---
def default_profiles() -> list[ChaosConfig]:
    """3 mức áp lực: bình thường → provider quá tải → gần sập.

    Cùng ``seed`` để rút thăm nhất quán giữa các profile (so sánh công bằng)."""
    return [
        ChaosConfig(
            name="baseline",
            description="Vận hành bình thường",
            primary_success_rate=0.75,
            backup_success_rate=0.85,
        ),
        ChaosConfig(
            name="degraded",
            description="Provider quá tải (bão 429/503)",
            primary_success_rate=0.50,
            backup_success_rate=0.65,
            cache_hit_rate=0.20,
        ),
        ChaosConfig(
            name="severe",
            description="Primary gần như sập",
            primary_success_rate=0.25,
            backup_success_rate=0.45,
            cache_hit_rate=0.20,
        ),
    ]
