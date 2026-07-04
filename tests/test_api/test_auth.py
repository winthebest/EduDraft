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


async def test_forgot_password_resets_and_logs_in_with_new_password(client):
    # Có tài khoản -> đặt lại mật khẩu ngay, đăng nhập được bằng mật khẩu mới.
    await client.post(
        "/api/v1/auth/register",
        json={"email": "forgot.me@example.com", "password": "oldsecret123", "display_name": "Quên Nhớ"},
    )
    await client.post("/api/v1/auth/logout")

    res = await client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "Forgot.Me@example.com", "new_password": "brandnew456"},
    )
    assert res.status_code == 200, res.text

    # Mật khẩu cũ không còn dùng được...
    old = await client.post(
        "/api/v1/auth/login",
        json={"email": "forgot.me@example.com", "password": "oldsecret123"},
    )
    assert old.status_code == 401
    # ...mật khẩu mới đăng nhập được.
    new = await client.post(
        "/api/v1/auth/login",
        json={"email": "forgot.me@example.com", "password": "brandnew456"},
    )
    assert new.status_code == 200, new.text


async def test_forgot_password_unknown_email_returns_404(client):
    res = await client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "nobody@example.com", "new_password": "whatever123"},
    )
    assert res.status_code == 404, res.text


async def test_forgot_password_short_password_returns_422(client):
    await client.post(
        "/api/v1/auth/register",
        json={"email": "shorty@example.com", "password": "oldsecret123", "display_name": "Shorty Pw"},
    )
    res = await client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "shorty@example.com", "new_password": "short"},
    )
    assert res.status_code == 422, res.text
