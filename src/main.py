import asyncio
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from src.api.routes import router
from src.config import get_settings
from src.observability import (
    install_request_id_log_factory,
    new_request_id,
    set_path_attribution,
)
from src.storage.database import init_db

# Thư viện ngoài log rất ồn -> ghim mức tối thiểu để log của app không bị chìm.
# Tách khỏi LOG_LEVEL của app. azure.*http_logging in cả headers mỗi lần poll OCR;
# langsmith spam 403 khi tracing bật mà key hỏng -> đẩy lên ERROR.
_NOISY_LOGGERS: dict[str, int] = {
    "httpx": logging.WARNING,
    "httpcore": logging.WARNING,
    "openai": logging.WARNING,
    "urllib3": logging.WARNING,
    "chromadb": logging.WARNING,
    "azure": logging.WARNING,
    "azure.core.pipeline.policies.http_logging_policy": logging.WARNING,
    "langsmith": logging.ERROR,
}

_request_logger = logging.getLogger("edudraft.request")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Vòng đời app: cấu hình log, seed DB, self-ping tùy chọn; dọn task khi tắt."""
    settings = get_settings()
    install_request_id_log_factory()  # gắn request_id vào mọi log record (để trace)
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s [%(request_id)s] %(name)s: %(message)s",
    )
    for name, level in _NOISY_LOGGERS.items():
        logging.getLogger(name).setLevel(level)
    init_db()  # tạo bảng + seed demo account
    print(f"Starting {settings.app_name} in {settings.app_env} mode")
    # Embedding theo EMBEDDING_PROVIDER; in rõ đã có key chưa -> thiếu key thì RAG trả [].
    print(
        f"Embedding = {settings.embedding_provider} ({settings.resolved_embedding_model}, "
        f"dim={settings.embedding_dimension}), configured={settings.embedding_configured}"
    )
    from src.meminfo import peak_rss_mb

    print(f"RAM lúc startup: peak RSS = {peak_rss_mb()} MB (trần Render free = 512 MB)")

    # Self-ping giữ ấm (chống cold-start) — mặc định TẮT, bật bằng SELF_PING_ENABLED.
    ping_task = None
    if settings.self_ping_enabled:
        from src.services.self_ping import self_ping_loop

        ping_url = settings.self_ping_url or f"http://localhost:{settings.app_port}/health"
        ping_task = asyncio.create_task(self_ping_loop(ping_url, settings.self_ping_interval_seconds))

    yield

    if ping_task is not None:
        ping_task.cancel()
        try:
            await ping_task
        except asyncio.CancelledError:
            pass
    print("Shutting down...")


app = FastAPI(
    title="EduDraft AI",
    description="Trợ lý sinh nháp giáo án Hóa học THPT lớp 10 — FastAPI + LangGraph",
    version="1.0.0",
    lifespan=lifespan,
)

settings = get_settings()
# Tách + strip để CORS_ORIGINS="https://a, https://b" (có khoảng trắng) vẫn khớp origin.
_cors_origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ObservabilityMiddleware:
    """Pure ASGI middleware: gắn request_id + log mọi request (kèm exception/traceback).

    Dùng ASGI thuần (không BaseHTTPMiddleware) để contextvar request_id set ở đây LAN
    chắc chắn xuống endpoint và ``run_in_threadpool`` (các bước sinh/check chạy blocking) -> mọi dòng log
    của cùng request mang cùng id, trace được. Exception chưa xử lý -> log traceback (lỗi
    gì + ở file/dòng nào) rồi ném tiếp để FastAPI trả 500. Bỏ qua /health.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("path") == "/health":
            await self.app(scope, receive, send)
            return

        rid = new_request_id()
        method, path = scope.get("method", "?"), scope.get("path", "?")
        set_path_attribution(path)  # gắn project_id + operation cho usage telemetry
        start = time.perf_counter()
        status = {"code": 500}

        async def send_wrapper(message: Message) -> None:
            """Chộp status code từ event http.response.start để log rồi chuyển tiếp."""
            if message["type"] == "http.response.start":
                status["code"] = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except Exception:
            elapsed_ms = (time.perf_counter() - start) * 1000
            _request_logger.exception("%s %s -> LỖI CHƯA XỬ LÝ sau %.0fms [rid=%s]", method, path, elapsed_ms, rid)
            raise
        elapsed_ms = (time.perf_counter() - start) * 1000
        _request_logger.info("%s %s -> %d trong %.0fms", method, path, status["code"], elapsed_ms)


app.add_middleware(ObservabilityMiddleware)

app.include_router(router, prefix="/api/v1")


@app.get("/health")
async def health() -> dict[str, str]:
    """Healthcheck nhẹ (bỏ qua log/middleware) cho Render + self-ping."""
    return {"status": "ok", "env": settings.app_env}
