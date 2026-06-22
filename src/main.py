import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes import router
from src.config import get_settings
from src.storage.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    init_db()  # tạo bảng + seed demo account
    print(f"Starting {settings.app_name} in {settings.app_env} mode")
    # In rõ provider embedding ĐÃ RESOLVE -> tránh "im lặng fallback về local"
    # (local nạp sentence-transformers/torch -> OOM 512MB trên Render free -> 502).
    print(
        f"Embedding provider = {settings.resolved_embedding_provider} "
        f"(cấu hình EMBEDDING_PROVIDER={settings.embedding_provider}, "
        f"có VOYAGE_API_KEY={bool(settings.voyage_api_key.strip())})"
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

app.include_router(router, prefix="/api/v1")


@app.get("/health")
async def health():
    return {"status": "ok", "env": settings.app_env}
