"""Auth API tests: register, HttpOnly cookie login, and token validation."""

from src.config import get_settings
from src.services.security import create_access_token


async def test_register_creates_user_and_logs_in(client):
    payload = {
        "email": "new.teacher@example.com",
        "password": "secret123",
        "display_name": "Cô giáo mới",
    }

    res = await client.post("/api/v1/auth/register", json=payload)

    assert res.status_code == 201, res.text
    body = res.json()
    assert body["user"]["email"] == "new.teacher@example.com"
    assert body["user"]["display_name"] == "Cô giáo mới"

    # Đăng ký xong cấp luôn phiên (cookie HttpOnly) -> /me trả 200 ngay, không cần đăng nhập lại.
    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == "new.teacher@example.com"


async def test_register_duplicate_email_returns_409(client):
    payload = {
        "email": "duplicate.teacher@example.com",
        "password": "secret123",
        "display_name": "Teacher",
    }
    first = await client.post("/api/v1/auth/register", json=payload)
    assert first.status_code == 201, first.text

    second = await client.post("/api/v1/auth/register", json=payload)
    assert second.status_code == 409


async def test_registered_user_can_login_with_http_only_cookie(client):
    settings = get_settings()
    payload = {
        "email": "login.teacher@example.com",
        "password": "secret123",
        "display_name": "",
    }
    created = await client.post("/api/v1/auth/register", json=payload)
    assert created.status_code == 201, created.text

    logged_in = await client.post(
        "/api/v1/auth/login",
        json={"email": "login.teacher@example.com", "password": "secret123"},
    )
    assert logged_in.status_code == 200, logged_in.text
    assert logged_in.json()["user"]["display_name"] == "login.teacher"
    assert logged_in.cookies.get(settings.auth_cookie_name)
    assert "httponly" in logged_in.headers["set-cookie"].lower()

    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == "login.teacher@example.com"

    projects = await client.get("/api/v1/projects")
    assert projects.status_code == 200


async def test_logout_clears_auth_cookie(client):
    res = await client.post(
        "/api/v1/auth/login",
        json={"email": "demo@edudraft.ai", "password": "demo123"},
    )
    assert res.status_code == 200, res.text

    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 200

    logged_out = await client.post("/api/v1/auth/logout")
    assert logged_out.status_code == 200
    assert logged_out.json() == {"status": "ok"}

    me_again = await client.get("/api/v1/auth/me")
    assert me_again.status_code == 401


async def test_invalid_jwt_is_rejected(client):
    res = await client.get(
        "/api/v1/projects",
        headers={"Authorization": "Bearer not-a-jwt"},
    )

    assert res.status_code == 401


async def test_expired_jwt_is_rejected(client):
    settings = get_settings()
    token = create_access_token(
        user_id=1,
        email="demo@edudraft.ai",
        secret_key=settings.jwt_secret_key,
        expires_minutes=-1,
        algorithm=settings.jwt_algorithm,
    )

    res = await client.get(
        "/api/v1/projects",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert res.status_code == 401
