"""Hash mật khẩu + JWT HS256, chỉ dùng thư viện chuẩn (không thêm dep)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any

_ITERATIONS = 120_000


class TokenError(ValueError):
    """JWT không hợp lệ hoặc đã hết hạn."""


def hash_password(password: str) -> str:
    """PBKDF2-HMAC-SHA256, format: pbkdf2$<salt_hex>$<hash_hex>."""
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, _ITERATIONS)
    return f"pbkdf2${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """So khớp mật khẩu với chuỗi băm đã lưu (scheme$salt$hash); False nếu sai định dạng."""
    try:
        scheme, salt_hex, hash_hex = stored.split("$", 2)
    except ValueError:
        return False
    if scheme != "pbkdf2":
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), _ITERATIONS)
    return hmac.compare_digest(dk.hex(), hash_hex)


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode((value + padding).encode("ascii"))


def _json_b64url(data: dict[str, Any]) -> str:
    payload = json.dumps(data, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return _b64url_encode(payload)


def _sign(signing_input: bytes, secret_key: str) -> str:
    digest = hmac.new(secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return _b64url_encode(digest)


def create_access_token(
    *,
    user_id: int,
    email: str,
    secret_key: str,
    expires_minutes: int,
    algorithm: str = "HS256",
) -> str:
    """Tạo JWT access token HS256 cho user hiện tại."""
    if algorithm != "HS256":
        raise ValueError("Chỉ hỗ trợ JWT HS256")
    now = int(time.time())
    header = {"alg": algorithm, "typ": "JWT"}
    payload = {
        "sub": str(user_id),
        "email": email,
        "iat": now,
        "exp": now + expires_minutes * 60,
    }
    signing_input = f"{_json_b64url(header)}.{_json_b64url(payload)}"
    signature = _sign(signing_input.encode("ascii"), secret_key)
    return f"{signing_input}.{signature}"


def decode_access_token(
    token: str,
    *,
    secret_key: str,
    algorithm: str = "HS256",
) -> dict[str, Any]:
    """Xác thực JWT access token và trả payload."""
    if algorithm != "HS256":
        raise TokenError("Thuật toán JWT không hỗ trợ")
    try:
        header_part, payload_part, signature = token.split(".", 2)
        signing_input = f"{header_part}.{payload_part}".encode("ascii")
        expected_signature = _sign(signing_input, secret_key)
        if not hmac.compare_digest(signature, expected_signature):
            raise TokenError("Chữ ký token không hợp lệ")

        header = json.loads(_b64url_decode(header_part))
        if header.get("alg") != algorithm or header.get("typ") != "JWT":
            raise TokenError("Header token không hợp lệ")

        payload = json.loads(_b64url_decode(payload_part))
        if int(payload.get("exp", 0)) < int(time.time()):
            raise TokenError("Token đã hết hạn")
        if not payload.get("sub"):
            raise TokenError("Token thiếu subject")
        return payload
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        raise TokenError("Token không hợp lệ") from exc
