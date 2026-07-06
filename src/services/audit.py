"""Ghi nhật ký thao tác quản trị (mục 11). Best-effort: lỗi ghi log không làm hỏng hành động."""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session

logger = logging.getLogger("edudraft.audit")


def record(
    db: Session,
    *,
    actor_id: int | None,
    action: str,
    target_type: str,
    target_id: int | None = None,
    before: dict | None = None,
    after: dict | None = None,
    success: bool = True,
) -> None:
    """Ghi 1 dòng admin_audit_logs (dùng chung session với hành động)."""
    try:
        from src.models.db_models import AdminAuditLog

        db.add(
            AdminAuditLog(
                actor_user_id=actor_id,
                action=action,
                target_type=target_type,
                target_id=target_id,
                before_data=before or {},
                after_data=after or {},
                success=success,
            )
        )
        db.commit()
    except Exception as exc:  # noqa: BLE001 - audit best-effort
        db.rollback()
        logger.warning("Không ghi được audit log (%s): %s", action, exc)
