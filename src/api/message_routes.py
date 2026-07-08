"""Người dùng gửi Hỗ trợ / Góp ý -> lưu DB cho admin xem (admin xem ở admin_routes)."""

from __future__ import annotations

from fastapi import APIRouter, status

from src.api.deps import DbDep, UserDep
from src.models.schemas import (
    FeedbackCreate,
    MyMessageRow,
    NotificationList,
    NotificationRow,
    SupportMessageCreate,
)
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


@router.get("/my-messages", response_model=list[MyMessageRow])
async def my_messages(db: DbDep, user: UserDep) -> list[MyMessageRow]:
    """Lịch sử Hỗ trợ/Góp ý của chính user + phản hồi admin (nếu có)."""
    rows = repositories.list_messages_for_user(db, user.id)
    return [
        MyMessageRow(
            id=m.id,
            kind=m.kind,
            category=m.category,
            content=m.content,
            status=m.status,
            created_at=m.created_at,
            reply=m.reply or "",
            replied_at=m.replied_at,
        )
        for m in rows
    ]


@router.get("/notifications", response_model=NotificationList)
async def my_notifications(db: DbDep, user: UserDep) -> NotificationList:
    """Phản hồi của admin cho các tin của tôi -> hiển thị trong chuông; unread = chưa xem."""
    rows = repositories.list_my_replies(db, user.id)
    items = [
        NotificationRow(
            id=m.id,
            kind=m.kind,
            category=m.category,
            content=m.content,
            reply=m.reply,
            replied_at=m.replied_at,
            reply_seen=m.reply_seen,
        )
        for m in rows
    ]
    unread = repositories.count_unseen_replies(db, user.id)
    return NotificationList(items=items, unread=unread)


@router.post("/notifications/read")
async def mark_notifications_read(db: DbDep, user: UserDep) -> dict:
    """Đánh dấu đã xem mọi phản hồi -> tắt badge chuông."""
    repositories.mark_replies_seen(db, user.id)
    return {"ok": True}
