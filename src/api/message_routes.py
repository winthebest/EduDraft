"""Người dùng gửi Hỗ trợ / Góp ý -> lưu DB cho admin xem (admin xem ở admin_routes)."""
from __future__ import annotations

from fastapi import APIRouter, status

from src.api.deps import DbDep, UserDep
from src.models.schemas import FeedbackCreate, SupportMessageCreate
from src.storage import repositories

router = APIRouter(tags=["messages"])


@router.post("/support", status_code=status.HTTP_201_CREATED)
async def submit_support(payload: SupportMessageCreate, db: DbDep, user: UserDep) -> dict:
    """Gửi yêu cầu hỗ trợ — luôn gắn user + email để admin phản hồi."""
    repositories.create_message(
        db,
        user_id=user.id,
        kind="support",
        email=(payload.email or user.email).strip(),
        content=payload.message.strip(),
    )
    return {"ok": True}


@router.post("/feedback", status_code=status.HTTP_201_CREATED)
async def submit_feedback(payload: FeedbackCreate, db: DbDep, user: UserDep) -> dict:
    """Gửi góp ý. Ẩn danh -> không lưu user_id/email theo lựa chọn của người dùng."""
    repositories.create_message(
        db,
        user_id=None if payload.anonymous else user.id,
        kind="feedback",
        category=payload.category,
        email="" if payload.anonymous else (payload.email or user.email).strip(),
        content=payload.content.strip(),
    )
    return {"ok": True}
