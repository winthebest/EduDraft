"""Auth routes: đăng ký, đăng nhập JWT qua HttpOnly cookie, đăng xuất."""
from __future__ import annotations

import json
import secrets
import urllib.parse
import urllib.request

from fastapi import APIRouter, HTTPException, Request, Response, status
from sqlalchemy.exc import IntegrityError

from src.api.deps import DbDep, UserDep
from src.config import get_settings
from src.models.db_models import User
from src.models.schemas import (
    AuthResponse,
    ChangePasswordRequest,
    GoogleLoginRequest,
    LoginRequest,
    RegisterRequest,
    UpdateProfileRequest,
    UserOut,
)
from src.services import login_throttle
from src.services.security import create_access_token, hash_password, verify_password
from src.storage import repositories

router = APIRouter(prefix="/auth", tags=["auth"])


def _normalize_email(email: str) -> str:
    normalized = email.strip().lower()
    if "@" not in normalized or normalized.startswith("@") or normalized.endswith("@"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Email không hợp lệ",
        )
    return normalized


def _user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        role=user.role,
    )


def _auth_response(user: User) -> AuthResponse:
    return AuthResponse(user=_user_out(user))


def _create_user_token(user: User) -> str:
    settings = get_settings()
    return create_access_token(
        user_id=user.id,
        email=user.email,
        secret_key=settings.jwt_secret_key,
        expires_minutes=settings.jwt_expires_minutes,
        algorithm=settings.jwt_algorithm,
    )


def _set_auth_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=token,
        max_age=settings.jwt_expires_minutes * 60,
        httponly=True,
        secure=settings.resolved_auth_cookie_secure,
        samesite=settings.auth_cookie_samesite,
        domain=settings.auth_cookie_domain or None,
        path=settings.auth_cookie_path,
    )


def _clear_auth_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=settings.auth_cookie_name,
        httponly=True,
        secure=settings.resolved_auth_cookie_secure,
        samesite=settings.auth_cookie_samesite,
        domain=settings.auth_cookie_domain or None,
        path=settings.auth_cookie_path,
    )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, response: Response, db: DbDep) -> AuthResponse:
    email = _normalize_email(payload.email)
    if repositories.get_user_by_email(db, email) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email đã được đăng ký",
        )

    display_name = payload.display_name.strip() or email.split("@", 1)[0]
    try:
        user = repositories.create_user(
            db,
            email=email,
            display_name=display_name,
            password_hash=hash_password(payload.password),
        )
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email đã được đăng ký",
        ) from exc

    # Đăng ký xong cấp luôn phiên (cookie) -> đăng nhập tự động, không bắt nhập lại.
    _set_auth_cookie(response, _create_user_token(user))
    return _auth_response(user)


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest, request: Request, response: Response, db: DbDep
) -> AuthResponse:
    ip = login_throttle.client_ip(request)
    login_throttle.assert_not_locked(ip)  # 429 nếu IP đã thất bại quá nhiều lần
    email = _normalize_email(payload.email)
    user = repositories.get_user_by_email(db, email)
    if user is None or not verify_password(payload.password, user.password_hash):
        login_throttle.record_failure(ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email hoặc mật khẩu không đúng",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tài khoản đã bị khóa",
        )
    login_throttle.reset(ip)  # đăng nhập đúng -> xoá bộ đếm thất bại
    _set_auth_cookie(response, _create_user_token(user))
    return _auth_response(user)


@router.get("/me", response_model=UserOut)
async def me(user: UserDep) -> UserOut:
    return _user_out(user)


@router.patch("/me", response_model=UserOut)
async def update_me(payload: UpdateProfileRequest, user: UserDep, db: DbDep) -> UserOut:
    """Cập nhật hồ sơ người dùng (hiện chỉ đổi họ và tên hiển thị)."""
    repositories.update_user(db, user, {"display_name": payload.display_name})
    return _user_out(user)


@router.post("/logout")
async def logout(response: Response) -> dict:
    _clear_auth_cookie(response)
    return {"status": "ok"}


@router.post("/change-password")
async def change_password(
    payload: ChangePasswordRequest, user: UserDep, db: DbDep
) -> dict:
    """Đổi mật khẩu: cần mật khẩu hiện tại đúng, mật khẩu mới khác mật khẩu cũ."""
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Mật khẩu hiện tại không đúng",
        )
    if verify_password(payload.new_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Mật khẩu mới phải khác mật khẩu hiện tại",
        )
    repositories.update_user(
        db, user, {"password_hash": hash_password(payload.new_password)}
    )
    return {"status": "ok"}


def _verify_google_credential(credential: str, client_id: str) -> dict:
    """Xác thực ID token Google qua endpoint tokeninfo (không cần thư viện crypto thêm)."""
    url = "https://oauth2.googleapis.com/tokeninfo?" + urllib.parse.urlencode(
        {"id_token": credential}
    )
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:  # noqa: S310 (URL cố định)
            info = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:  # mạng lỗi / token sai -> coi như không hợp lệ
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Không xác thực được tài khoản Google",
        ) from exc
    if info.get("aud") != client_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token Google không khớp ứng dụng",
        )
    if info.get("iss") not in ("accounts.google.com", "https://accounts.google.com"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Token Google không hợp lệ"
        )
    if str(info.get("email_verified", "")).lower() != "true":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email Google chưa được xác minh",
        )
    return info


@router.post("/google", response_model=AuthResponse)
def google_login(
    payload: GoogleLoginRequest, response: Response, db: DbDep
) -> AuthResponse:
    """Đăng nhập bằng Google: xác thực ID token, tự tạo tài khoản nếu email chưa có."""
    settings = get_settings()
    if not settings.google_client_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Đăng nhập Google chưa được cấu hình",
        )
    info = _verify_google_credential(payload.credential, settings.google_client_id)
    email = _normalize_email(info.get("email", ""))
    user = repositories.get_user_by_email(db, email)
    if user is None:
        display_name = (info.get("name") or email.split("@", 1)[0]).strip()
        # Tài khoản Google không dùng mật khẩu cục bộ -> đặt mật khẩu ngẫu nhiên không thể đoán.
        user = repositories.create_user(
            db,
            email=email,
            display_name=display_name,
            password_hash=hash_password(secrets.token_urlsafe(32)),
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Tài khoản đã bị khóa"
        )
    _set_auth_cookie(response, _create_user_token(user))
    return _auth_response(user)
