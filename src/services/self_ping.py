"""Self-ping giữ ấm instance — chống cold-start trên Render free tier.

Render free spin-down instance sau ~15 phút không có request HTTP. Vòng lặp này định kỳ
GET `/health` (mặc định nội bộ theo app_port) để tạo hoạt động, chạy như một background
task trong lifespan của FastAPI và bị hủy khi shutdown.

Mặc định TẮT (`SELF_PING_ENABLED=false`). Lưu ý: ping nội bộ chỉ giữ ấm KHI tiến trình còn
sống — nếu instance đã ngủ thì không có gì chạy để ping. Để chắc chắn, kết hợp một cron
NGOÀI (GitHub Actions) ping URL công khai — xem `.github/workflows/keepalive.yml`.
"""

from __future__ import annotations

import asyncio
import logging

import httpx

logger = logging.getLogger("edudraft.self_ping")


async def self_ping_loop(url: str, interval_seconds: int) -> None:
    """Định kỳ GET ``url`` mỗi ``interval_seconds`` giây cho tới khi bị hủy.

    Lỗi mạng được nuốt + log để vòng lặp keep-alive không bao giờ chết giữa chừng.
    """
    logger.info("Self-ping BẬT: GET %s mỗi %ds", url, interval_seconds)
    async with httpx.AsyncClient(timeout=10.0) as client:
        while True:
            await asyncio.sleep(interval_seconds)
            try:
                resp = await client.get(url)
                logger.info("Self-ping %s -> %d", url, resp.status_code)
            except Exception as exc:  # noqa: BLE001 - keep-alive loop phải sống sót mọi lỗi
                logger.warning("Self-ping lỗi (bỏ qua, thử lại sau): %s", exc)
