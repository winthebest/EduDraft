"""Auth routes: đăng ký, đăng nhập JWT qua HttpOnly cookie, đăng xuất."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError

from src.api.deps import DbDep, UserDep
from src.config import get_settings
from src.models.db_models import User
from src.models.schemas import AuthResponse, LoginRequest, RegisterRequest, UserOut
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
    return UserOut(id=user.id, email=user.email, display_name=user.display_name)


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
async def register(payload: RegisterRequest, db: DbDep) -> AuthResponse:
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

    return _auth_response(user)


@router.post("/login", response_model=AuthResponse)
async def login(payload: LoginRequest, response: Response, db: DbDep) -> AuthResponse:
    email = _normalize_email(payload.email)
    user = repositories.get_user_by_email(db, email)
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email hoặc mật khẩu không đúng",
        )
    _set_auth_cookie(response, _create_user_token(user))
    return _auth_response(user)


@router.get("/me", response_model=UserOut)
async def me(user: UserDep) -> UserOut:
    return _user_out(user)


@router.post("/logout")
async def logout(response: Response) -> dict:
    _clear_auth_cookie(response)
    return {"status": "ok"}
