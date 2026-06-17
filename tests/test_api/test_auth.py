"""Auth API tests: register, JWT login, and token validation."""

from src.config import get_settings
from src.services.security import create_access_token


async def test_register_returns_jwt_and_allows_access(client):
    payload = {
        "email": "new.teacher@example.com",
        "password": "secret123",
        "display_name": "Cô giáo mới",
    }

    res = await client.post("/api/v1/auth/register", json=payload)

    assert res.status_code == 201, res.text
    body = res.json()
    assert body["token_type"] == "bearer"
    assert len(body["token"].split(".")) == 3
    assert body["user"]["email"] == "new.teacher@example.com"
    assert body["user"]["display_name"] == "Cô giáo mới"

    projects = await client.get(
        "/api/v1/projects",
        headers={"Authorization": f"Bearer {body['token']}"},
    )
    assert projects.status_code == 200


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


async def test_registered_user_can_login_with_jwt(client):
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
    assert logged_in.json()["token_type"] == "bearer"
    assert len(logged_in.json()["token"].split(".")) == 3
    assert logged_in.json()["user"]["display_name"] == "login.teacher"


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
