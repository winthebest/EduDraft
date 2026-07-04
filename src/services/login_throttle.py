"""Chống brute-force / credential-stuffing cho đăng nhập (bảo mật).

In-memory per-process (Render free = 1 instance là đủ; nhiều instance cần Redis — chưa làm,
xem [[llm-provider-qwen-dashscope]]). Đếm số lần ĐĂNG NHẬP THẤT BẠI theo IP trong cửa sổ
trượt; vượt ngưỡng -> khoá tạm và trả 429. Đăng nhập THÀNH CÔNG xoá bộ đếm của IP đó.

PBKDF2 đã làm mỗi lần thử tốn ~chục ms, nhưng không chặn được kẻ thử hàng loạt -> lớp này
giới hạn tần suất để chặn dò mật khẩu.
"""
from __future__ import annotations

import threading
import time

from fastapi import HTTPException, Request, status

# Ngưỡng: tối đa _MAX_FAILS lần thất bại / _WINDOW_S giây / IP -> khoá tới khi cửa sổ trôi qua.
_WINDOW_S = 15 * 60
_MAX_FAILS = 10

_LOCK = threading.Lock()
_fails: dict[str, list[float]] = {}


def client_ip(request: Request) -> str:
    """IP client gốc. Sau proxy (Vercel/Render) lấy phần tử đầu của X-Forwarded-For."""
    xff = request.headers.get("x-forwarded-for", "")
    if xff:
        return xff.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _pruned(timestamps: list[float], now: float) -> list[float]:
    cutoff = now - _WINDOW_S
    return [t for t in timestamps if t >= cutoff]


def assert_not_locked(ip: str) -> None:
    """Raise 429 nếu IP đã vượt ngưỡng thất bại trong cửa sổ hiện tại."""
    now = time.monotonic()
    with _LOCK:
        fails = _pruned(_fails.get(ip, []), now)
        _fails[ip] = fails
        if len(fails) >= _MAX_FAILS:
            retry = max(1, int(_WINDOW_S - (now - fails[0])))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    "Quá nhiều lần đăng nhập thất bại. "
                    f"Vui lòng thử lại sau ~{max(1, retry // 60)} phút."
                ),
                headers={"Retry-After": str(retry)},
            )


def record_failure(ip: str) -> None:
    """Ghi 1 lần đăng nhập thất bại cho IP."""
    now = time.monotonic()
    with _LOCK:
        fails = _pruned(_fails.get(ip, []), now)
        fails.append(now)
        _fails[ip] = fails


def reset(ip: str) -> None:
    """Xoá bộ đếm khi đăng nhập thành công."""
    with _LOCK:
        _fails.pop(ip, None)


# ---- Trần tạo tài khoản DEMO (nút "dùng thử" ở màn đăng nhập) ----
# Khác bộ đếm thất bại ở trên: đây đếm số acc demo ĐÃ TẠO THÀNH CÔNG mỗi IP mỗi giờ,
# chống spam bấm nút đẻ rác DB. Cũng in-memory per-process như trên.
_DEMO_WINDOW_S = 60 * 60
_demo_hits: dict[str, list[float]] = {}


def assert_demo_quota(ip: str, max_per_hour: int) -> None:
    """Raise 429 nếu IP đã tạo đủ số acc demo trong 1 giờ gần nhất."""
    now = time.monotonic()
    with _LOCK:
        cutoff = now - _DEMO_WINDOW_S
        hits = [t for t in _demo_hits.get(ip, []) if t >= cutoff]
        _demo_hits[ip] = hits
        if len(hits) >= max_per_hour:
            retry = max(1, int(_DEMO_WINDOW_S - (now - hits[0])))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    "Bạn đã tạo quá nhiều tài khoản dùng thử. "
                    f"Vui lòng thử lại sau ~{max(1, retry // 60)} phút."
                ),
                headers={"Retry-After": str(retry)},
            )


def record_demo(ip: str) -> None:
    """Ghi 1 lần tạo acc demo thành công cho IP."""
    now = time.monotonic()
    with _LOCK:
        hits = [t for t in _demo_hits.get(ip, []) if t >= now - _DEMO_WINDOW_S]
        hits.append(now)
        _demo_hits[ip] = hits


# ---- Trần gửi yêu cầu "quên mật khẩu" (link ở màn đăng nhập) ----
# Endpoint công khai (không cần đăng nhập) -> chặn spam đẻ rác tin Hỗ trợ. In-memory
# per-process như các bộ đếm trên.
_FORGOT_WINDOW_S = 60 * 60
_FORGOT_MAX_PER_HOUR = 5
_forgot_hits: dict[str, list[float]] = {}


def assert_forgot_quota(ip: str) -> None:
    """Raise 429 nếu IP đã gửi quá nhiều yêu cầu quên mật khẩu trong 1 giờ gần nhất."""
    now = time.monotonic()
    with _LOCK:
        cutoff = now - _FORGOT_WINDOW_S
        hits = [t for t in _forgot_hits.get(ip, []) if t >= cutoff]
        _forgot_hits[ip] = hits
        if len(hits) >= _FORGOT_MAX_PER_HOUR:
            retry = max(1, int(_FORGOT_WINDOW_S - (now - hits[0])))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    "Bạn đã gửi quá nhiều yêu cầu. "
                    f"Vui lòng thử lại sau ~{max(1, retry // 60)} phút."
                ),
                headers={"Retry-After": str(retry)},
            )


def record_forgot(ip: str) -> None:
    """Ghi 1 lần gửi yêu cầu quên mật khẩu thành công cho IP."""
    now = time.monotonic()
    with _LOCK:
        hits = [t for t in _forgot_hits.get(ip, []) if t >= now - _FORGOT_WINDOW_S]
        hits.append(now)
        _forgot_hits[ip] = hits
