"""Backend cache in-memory — mô phỏng API kiểu Redis (get/setex) NHƯNG không import
thư viện redis và không mở cổng nào.

Vì sao không dùng Redis thật ở harness: (1) tránh phụ thuộc network/binary khi chấm
điểm; (2) nhiều máy dev đã chạy Redis ở cổng 6379 -> đụng cổng. Backend ở đây là 1 dict
thuần, cùng *hình dạng* API để sau này thay bằng Redis thật chỉ cần đổi lớp này."""

from __future__ import annotations


class InMemoryCache:
    """Store key->value tối giản, cùng chữ ký ``get`` / ``setex`` như redis-py.

    TTL được ghi nhận để mô phỏng nhưng không có tiến trình hết hạn nền — harness chạy
    trong 1 tiến trình, đủ cho mục đích đo tỉ lệ trúng cache."""

    def __init__(self) -> None:
        self._store: dict[str, str] = {}
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> str | None:
        val = self._store.get(key)
        if val is None:
            self.misses += 1
        else:
            self.hits += 1
        return val

    def setex(self, key: str, ttl_seconds: int, value: str) -> None:
        # ttl_seconds giữ cho tương thích chữ ký Redis; không thực thi hết hạn ở harness.
        _ = ttl_seconds
        self._store[key] = value

    @property
    def hit_rate(self) -> float:
        total = self.hits + self.misses
        return self.hits / total if total else 0.0
