"""Auth routes: đăng ký, đăng nhập JWT, đăng xuất phía client."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from sqlalchemy.exc import IntegrityError

from src.api.deps import DbDep, UserDep
from src.config import get_settings
from src.models.db_models import User
from src.models.schemas import LoginRequest, LoginResponse, RegisterRequest, UserOut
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


def _token_response(user: User) -> LoginResponse:
    settings = get_settings()
    token = create_access_token(
        user_id=user.id,
        email=user.email,
        secret_key=settings.jwt_secret_key,
        expires_minutes=settings.jwt_expires_minutes,
        algorithm=settings.jwt_algorithm,
    )
    return LoginResponse(
        token=token,
        user=UserOut(id=user.id, email=user.email, display_name=user.display_name),
    )


@router.post("/register", response_model=LoginResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, db: DbDep) -> LoginResponse:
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

    return _token_response(user)


@router.post("/login", response_model=LoginResponse)
async def login(payload: LoginRequest, db: DbDep) -> LoginResponse:
    email = _normalize_email(payload.email)
    user = repositories.get_user_by_email(db, email)
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email hoặc mật khẩu không đúng",
        )
    return _token_response(user)


@router.post("/logout")
async def logout(_user: UserDep) -> dict:
    return {"status": "ok"}
