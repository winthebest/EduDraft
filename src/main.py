import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes import router
from src.config import get_settings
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
async def lifespan(app: FastAPI):
    settings = get_settings()
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    for name, level in _NOISY_LOGGERS.items():
        logging.getLogger(name).setLevel(level)
    init_db()  # tạo bảng + seed demo account
    print(f"Starting {settings.app_name} in {settings.app_env} mode")
    # Embedding all-in Voyage; in rõ đã cấu hình key chưa -> thiếu key thì RAG trả [].
    print(
        f"Embedding = Voyage ({settings.voyage_model}, dim={settings.embedding_dimension}), "
        f"có VOYAGE_API_KEY={settings.voyage_configured}"
    )
    from src.meminfo import peak_rss_mb

    print(f"RAM lúc startup: peak RSS = {peak_rss_mb()} MB (trần Render free = 512 MB)")
    yield
    print("Shutting down...")


app = FastAPI(
    title="EduDraft AI",
    description="Trợ lý sinh nháp giáo án Hóa học THCS — FastAPI + LangGraph",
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

@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log mọi request: METHOD /path -> status trong Xms. Bỏ qua /health (Render ping liên tục)."""
    if request.url.path == "/health":
        return await call_next(request)
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000
    _request_logger.info(
        "%s %s -> %d trong %.0fms",
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
    )
    return response


app.include_router(router, prefix="/api/v1")


@app.get("/health")
async def health():
    return {"status": "ok", "env": settings.app_env}
