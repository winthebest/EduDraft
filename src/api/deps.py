"""FastAPI dependencies dùng chung: DB session + current user (JWT Bearer)."""
from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from src.config import get_settings
from src.models.db_models import User
from src.services.security import TokenError, decode_access_token
from src.storage import repositories
from src.storage.database import get_db


async def get_current_user(
    db: Annotated[Session, Depends(get_db)],
    authorization: Annotated[str | None, Header()] = None,
) -> User:
    """Đọc 'Authorization: Bearer <jwt>' và tra user theo subject trong token."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Thiếu token xác thực"
        )
    token = authorization.split(" ", 1)[1].strip()
    settings = get_settings()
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
    return user


DbDep = Annotated[Session, Depends(get_db)]
UserDep = Annotated[User, Depends(get_current_user)]
