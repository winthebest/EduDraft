"""FastAPI dependencies dùng chung: DB session + current user (JWT cookie/Bearer)."""
from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from src.config import get_settings
from src.models.db_models import User
from src.services.security import TokenError, decode_access_token
from src.storage import repositories
from src.storage.database import get_db


async def get_current_user(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    authorization: Annotated[str | None, Header()] = None,
) -> User:
    """Đọc JWT từ HttpOnly cookie, fallback 'Authorization: Bearer <jwt>'."""
    settings = get_settings()
    token = request.cookies.get(settings.auth_cookie_name)
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Thiếu token xác thực"
        )

    try:
        payload = decode_access_token(
            token,
            secret_key=settings.jwt_secret_key,
            algorithm=settings.jwt_algorithm,
        )
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError, TokenError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token không hợp lệ hoặc đã hết hạn",
        ) from None

    user = repositories.get_user_by_id(db, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Người dùng không còn tồn tại",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tài khoản đã bị khóa",
        )
    # Quy mọi lượt gọi LLM trong request này về user (đo usage); LAN xuống threadpool.
    from src.observability import current_user_id_var

    current_user_id_var.set(user.id)
    return user


async def get_current_admin(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Cho phép admin chính HOẶC admin phụ (chỉ xem). Dùng cho các route ĐỌC dữ liệu quản trị."""
    if user.role not in ("admin", "admin_viewer"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Yêu cầu quyền quản trị",
        )
    return user


async def get_current_admin_write(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    """CHỈ admin chính. Dùng cho các route GHI (đổi vai trò, khóa/xóa, hạn mức, trả lời tin…).

    Admin phụ (admin_viewer) chỉ được xem -> bị chặn 403 ở đây.
    """
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tài khoản chỉ có quyền xem, không thể thực hiện thao tác này",
        )
    return user


async def get_user_within_quota(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Chặn sinh khi user đã vượt hạn mức tháng (chỉ khi QUOTA_ENFORCE bật) -> 429.

    Riêng acc demo tự tạo (users.demo_token != NULL): hạn mức chặn CỨNG bất kể
    QUOTA_ENFORCE — khách vãng lai không được đốt ngân sách LLM chung.
    """
    from src.services import quota

    message = quota.over_limit(db, user.id, force=user.demo_token is not None)
    if message:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=message
        )
    return user


DbDep = Annotated[Session, Depends(get_db)]
UserDep = Annotated[User, Depends(get_current_user)]
# Route ĐỌC dữ liệu quản trị: admin chính hoặc admin phụ (chỉ xem).
AdminDep = Annotated[User, Depends(get_current_admin)]
# Route GHI (đổi vai trò/khóa/xóa/hạn mức/trả lời…): chỉ admin chính.
AdminWriteDep = Annotated[User, Depends(get_current_admin_write)]
# Dùng cho các endpoint TIÊU TỐN LLM: như UserDep nhưng chặn nếu vượt hạn mức.
QuotaUserDep = Annotated[User, Depends(get_user_within_quota)]
