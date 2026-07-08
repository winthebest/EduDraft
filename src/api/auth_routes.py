"""Auth routes: đăng ký, đăng nhập JWT qua HttpOnly cookie, đăng xuất."""

from __future__ import annotations

import json
import secrets
import urllib.parse
import urllib.request

from fastapi import APIRouter, HTTPException, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.exc import IntegrityError

from src.api.deps import DbDep, UserDep
from src.config import get_settings
from src.models.db_models import User
from src.models.schemas import (
    AuthResponse,
    ChangePasswordRequest,
    DemoLoginRequest,
    ForgotPasswordRequest,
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
    """Đăng ký tài khoản mới + đặt cookie phiên; email đã tồn tại -> 409."""
    email = _normalize_email(payload.email)
    if repositories.get_user_by_email(db, email) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email đã được đăng ký",
        )

    display_name = payload.display_name.strip() or email.split("@", 1)[0]
    # Băm PBKDF2 (CPU-bound) chạy ở threadpool để không chặn event loop (1 worker Render).
    password_hash = await run_in_threadpool(hash_password, payload.password)
    try:
        user = repositories.create_user(
            db,
            email=email,
            display_name=display_name,
            password_hash=password_hash,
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
async def login(payload: LoginRequest, request: Request, response: Response, db: DbDep) -> AuthResponse:
    """Đăng nhập bằng email/mật khẩu + đặt cookie phiên; chống dò mật khẩu theo IP."""
    ip = login_throttle.client_ip(request)
    login_throttle.assert_not_locked(ip)  # 429 nếu IP đã thất bại quá nhiều lần
    email = _normalize_email(payload.email)
    user = repositories.get_user_by_email(db, email)
    # Xác minh PBKDF2 (CPU-bound) ở threadpool -> nhiều login song song không đóng băng
    # event loop (nếu không, /health cũng treo và Render restart -> 502 khi đông người).
    password_ok = user is not None and await run_in_threadpool(verify_password, payload.password, user.password_hash)
    if not password_ok:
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


@router.post("/demo", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def demo_login(payload: DemoLoginRequest, request: Request, response: Response, db: DbDep) -> AuthResponse:
    """Nút 'dùng thử nhanh': tạo acc demo MỚI mỗi click rồi đăng nhập luôn (set cookie).

    - kind='user'  -> role user, workspace riêng, hạn mức giáo án/tháng chặn CỨNG.
    - kind='admin' -> role admin_viewer (admin phụ CHỈ XEM — backend chặn 403 mọi thao
      tác ghi ở deps.get_current_admin_write).
    Acc đánh dấu qua users.demo_token -> dọn tự động sau demo_account_ttl_days.
    """
    settings = get_settings()
    if not settings.demo_login_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chế độ dùng thử nhanh đang tắt",
        )
    ip = login_throttle.client_ip(request)
    login_throttle.assert_demo_quota(ip, settings.demo_accounts_per_ip_hour)

    is_admin = payload.kind == "admin"
    # Thử lại vài lần phòng trùng email (token 8 hex ~ xác suất trùng không đáng kể).
    user = None
    for _ in range(3):
        token = secrets.token_hex(4)
        prefix = "adminphu" if is_admin else "dungthu"
        email = f"{prefix}-{token}@demo.edudraft.ai"
        # Băm ở threadpool để nhiều click "dùng thử" đồng thời không chặn event loop.
        demo_pw_hash = await run_in_threadpool(hash_password, secrets.token_urlsafe(32))
        try:
            user = repositories.create_user(
                db,
                email=email,
                display_name="Quản trị dùng thử (chỉ xem)" if is_admin else "Giáo viên dùng thử",
                # Mật khẩu ngẫu nhiên không ai biết -> acc chỉ vào được qua phiên cookie này.
                password_hash=demo_pw_hash,
                role="admin_viewer" if is_admin else "user",
                demo_token=token,
            )
            break
        except IntegrityError:
            db.rollback()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Không tạo được tài khoản dùng thử, vui lòng thử lại",
        )

    # Hạn mức cứng cho acc demo role user (admin_viewer không sinh giáo án).
    if not is_admin and settings.demo_lesson_limit > 0:
        repositories.upsert_quota(db, user.id, {"monthly_lesson_limit": settings.demo_lesson_limit})

    login_throttle.record_demo(ip)
    _set_auth_cookie(response, _create_user_token(user))
    return _auth_response(user)


@router.get("/me", response_model=UserOut)
async def me(user: UserDep) -> UserOut:
    """Thông tin tài khoản đang đăng nhập (giải mã từ cookie/token)."""
    return _user_out(user)


@router.patch("/me", response_model=UserOut)
async def update_me(payload: UpdateProfileRequest, user: UserDep, db: DbDep) -> UserOut:
    """Cập nhật hồ sơ người dùng (hiện chỉ đổi họ và tên hiển thị)."""
    repositories.update_user(db, user, {"display_name": payload.display_name})
    return _user_out(user)


@router.post("/logout")
async def logout(response: Response) -> dict:
    """Đăng xuất: xóa cookie phiên."""
    _clear_auth_cookie(response)
    return {"status": "ok"}


@router.post("/change-password")
async def change_password(payload: ChangePasswordRequest, user: UserDep, db: DbDep) -> dict:
    """Đổi mật khẩu: cần mật khẩu hiện tại đúng, mật khẩu mới khác mật khẩu cũ."""
    if not await run_in_threadpool(verify_password, payload.current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Mật khẩu hiện tại không đúng",
        )
    if await run_in_threadpool(verify_password, payload.new_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Mật khẩu mới phải khác mật khẩu hiện tại",
        )
    new_hash = await run_in_threadpool(hash_password, payload.new_password)
    repositories.update_user(db, user, {"password_hash": new_hash})
    return {"status": "ok"}


@router.post("/forgot-password")
async def forgot_password(payload: ForgotPasswordRequest, request: Request, db: DbDep) -> dict:
    """Quên mật khẩu (công khai): tự đặt lại mật khẩu NGAY, KHÔNG xác minh danh tính.

    CẢNH BÁO BẢO MẬT: không có bước xác minh (email/OTP) nên ai biết email cũng đổi
    được mật khẩu tài khoản đó. Làm theo yêu cầu cho bản demo/nội bộ; production thật
    nên chuyển sang OTP/link qua email. Giới hạn tần suất theo IP để giảm lạm dụng.
    """
    ip = login_throttle.client_ip(request)
    login_throttle.assert_forgot_quota(ip)  # 429 nếu 1 IP đổi mật khẩu quá nhiều lần
    email = _normalize_email(payload.email)
    user = repositories.get_user_by_email(db, email)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Email chưa được đăng ký",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tài khoản đã bị khóa",
        )
    new_hash = await run_in_threadpool(hash_password, payload.new_password)
    repositories.update_user(db, user, {"password_hash": new_hash})
    login_throttle.record_forgot(ip)
    return {"status": "ok"}


def _verify_google_credential(credential: str, client_id: str) -> dict:
    """Xác thực ID token Google qua endpoint tokeninfo (không cần thư viện crypto thêm)."""
    url = "https://oauth2.googleapis.com/tokeninfo?" + urllib.parse.urlencode({"id_token": credential})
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
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token Google không hợp lệ")
    if str(info.get("email_verified", "")).lower() != "true":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email Google chưa được xác minh",
        )
    return info


@router.post("/google", response_model=AuthResponse)
def google_login(payload: GoogleLoginRequest, response: Response, db: DbDep) -> AuthResponse:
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
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Tài khoản đã bị khóa")
    _set_auth_cookie(response, _create_user_token(user))
    return _auth_response(user)
