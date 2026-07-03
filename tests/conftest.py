"""Test fixtures cho EduDraft — dùng DB SQLite tạm và TestClient đồng bộ."""
import os
import tempfile

# Đặt env TRƯỚC khi import src (config/database đọc lúc import).
# Thư mục tạm RIÊNG mỗi lần chạy (mkdtemp: unique, quyền 0700, của user hiện tại). Tránh
# đường dẫn CỐ ĐỊNH dùng chung -> hết lỗi "attempt to write a readonly database" trên runner
# tự host khi còn file/thư mục sót từ lần trước (user/quyền khác) hoặc 2 job chạy song song.
_TMP_DIR = tempfile.mkdtemp(prefix="edudraft_test_")
_TMP_DB = os.path.join(_TMP_DIR, "edudraft_test.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB}"
os.environ["APP_ENV"] = "test"
os.environ["OPENAI_API_KEY"] = ""  # ép dùng mock fallback trong test
# Tắt rate limiter LLM trong test (không phụ thuộc .env máy dev -> tránh chèn sleep giãn RPM).
os.environ["LLM_MAX_RPM"] = "0"
os.environ["LLM_MAX_CONCURRENCY"] = "0"
# Tắt OCR engine ngoài để test không chạm mạng (Azure Document Intelligence).
os.environ["AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT"] = ""
os.environ["AZURE_DOCUMENT_INTELLIGENCE_KEY"] = ""
# Admin CHÍNH seed từ env (demo@ giờ chỉ còn role user — không acc demo nào giữ admin).
os.environ["ADMIN_EMAIL"] = "admin@test.local"
os.environ["ADMIN_PASSWORD"] = "admin-test-123"

import httpx  # noqa: E402
import pytest_asyncio  # noqa: E402

from src.main import app  # noqa: E402
from src.storage.database import init_db  # noqa: E402


@pytest_asyncio.fixture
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
    """Client đã đăng nhập ADMIN CHÍNH (seed từ ADMIN_EMAIL/ADMIN_PASSWORD ở env test).

    Trước đây demo@ được seed làm admin nên fixture này vừa đóng vai user thường vừa gọi
    được /admin. Giữ nguyên cả hai vai bằng acc admin env (demo@ giờ chỉ còn role user).
    """
    res = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@test.local", "password": "admin-test-123"},
    )
    assert res.status_code == 200, res.text
    yield client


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
