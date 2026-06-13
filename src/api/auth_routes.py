"""Auth demo (mục 6.1): login trả token, logout xóa token."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from src.api.deps import DbDep, UserDep
from src.models.schemas import LoginRequest, LoginResponse, UserOut
from src.services.security import new_token, verify_password
from src.storage import repositories

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
async def login(payload: LoginRequest, db: DbDep) -> LoginResponse:
    user = repositories.get_user_by_email(db, payload.email)
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email hoặc mật khẩu không đúng",
        )
    user.demo_token = new_token()
    db.commit()
    return LoginResponse(
        token=user.demo_token,
        user=UserOut(id=user.id, email=user.email, display_name=user.display_name),
    )


@router.post("/logout")
async def logout(user: UserDep, db: DbDep) -> dict:
    user.demo_token = None
    db.commit()
    return {"status": "ok"}
