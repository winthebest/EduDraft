"""Test fixtures cho EduDraft — dùng DB SQLite tạm và TestClient đồng bộ."""
import os
import tempfile

# Đặt env TRƯỚC khi import src (config/database đọc lúc import).
_TMP_DB = os.path.join(tempfile.gettempdir(), "edudraft_test.db")
if os.path.exists(_TMP_DB):
    os.remove(_TMP_DB)
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB}"
os.environ["APP_ENV"] = "test"
os.environ["OPENAI_API_KEY"] = ""  # ép dùng mock fallback trong test

import httpx  # noqa: E402
import pytest_asyncio  # noqa: E402

from src.main import app  # noqa: E402
from src.storage.database import init_db  # noqa: E402


@pytest_asyncio.fixture(scope="session")
async def client():
    init_db()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://testserver",
    ) as c:
        yield c


@pytest_asyncio.fixture
async def auth_client(client):
    """Client đã đăng nhập demo, gắn sẵn header Authorization."""
    res = await client.post(
        "/api/v1/auth/login",
        json={"email": "demo@edudraft.ai", "password": "demo123"},
    )
    assert res.status_code == 200, res.text
    token = res.json()["token"]
    client.headers.update({"Authorization": f"Bearer {token}"})
    yield client
    client.headers.pop("Authorization", None)


@pytest_asyncio.fixture
async def sample_project(auth_client):
    payload = {
        "title": "Phản ứng hóa học",
        "grade_level": 8,
        "unit_topic": "Phản ứng hóa học",
        "lesson_type": "thuc_hanh",
        "student_level": "mixed",
        "objectives": ["Nêu khái niệm phản ứng hóa học"],
        "key_concepts": ["Chất tham gia", "Sản phẩm"],
    }
    res = await auth_client.post("/api/v1/projects", json=payload)
    assert res.status_code == 201, res.text
    return res.json()
