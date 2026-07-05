"""Quota & kiểm soát chi phí theo THÁNG (giờ VN) — GĐ5.

3 chiều hạn mức: chi phí (USD), token, số giáo án. Hạn mức None/0 = KHÔNG giới hạn.
Mỗi user dùng hạn mức mặc định (config `quota_default_*`) trừ khi có dòng override trong
bảng `user_quotas` (enabled=True). Lượt dùng tính từ usage_events + lesson_projects trong
tháng hiện tại.

Trạng thái theo % cao nhất giữa các chiều: <80 normal · 80–90 warning · 90–100 danger ·
≥100 exceeded. Khi bật `quota_enforce` và đã vượt -> chặn sinh (caller trả 429).

Service KHÔNG phụ thuộc FastAPI: `over_limit()` trả message để caller quyết định cách chặn.
"""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.config import get_settings
from src.models.db_models import LessonProject, UsageEvent, User, UserQuota
from src.services.metrics import month_start_utc

# Tên hiển thị từng chiều (cho thông báo chặn).
_DIM_LABEL = {
    "cost": "chi phí",
    "tokens": "token",
    "lessons": "số giáo án",
}


def _nz(value: float | int | None) -> float | int | None:
    """Coi 0 là 'không giới hạn' (None) để hạn mức env 0 = unlimited."""
    return value if value else None


def effective_limits(db: Session, user_id: int) -> dict:
    """Hạn mức áp dụng cho user: override (nếu có & enabled) > mặc định env. None = unlimited."""
    settings = get_settings()
    row = db.scalar(select(UserQuota).where(UserQuota.user_id == user_id))
    has_override = bool(row and row.enabled)
    if has_override:
        limits = {
            "cost": _nz(row.monthly_cost_limit),
            "tokens": _nz(row.monthly_token_limit),
            "lessons": _nz(row.monthly_lesson_limit),
        }
    else:
        limits = {
            "cost": _nz(settings.quota_default_cost_usd),
            "tokens": _nz(settings.quota_default_tokens),
            "lessons": _nz(settings.quota_default_lessons),
        }
    limits["has_override"] = has_override
    return limits


def current_usage(db: Session, user_id: int) -> dict:
    """Lượt dùng THÁNG NÀY của user: chi phí, token, số giáo án (theo giờ VN)."""
    month = month_start_utc()
    cost = (
        db.scalar(
            select(func.coalesce(func.sum(UsageEvent.cost_usd), 0.0)).where(
                UsageEvent.user_id == user_id, UsageEvent.created_at >= month
            )
        )
        or 0.0
    )
    tokens = (
        db.scalar(
            select(func.coalesce(func.sum(UsageEvent.total_tokens), 0)).where(
                UsageEvent.user_id == user_id, UsageEvent.created_at >= month
            )
        )
        or 0
    )
    lessons = (
        db.scalar(
            select(func.count(LessonProject.id)).where(
                LessonProject.owner_id == user_id, LessonProject.created_at >= month
            )
        )
        or 0
    )
    return {"cost": round(float(cost), 4), "tokens": int(tokens), "lessons": int(lessons)}


def _pct(used: float, limit: float | None) -> float:
    if not limit:
        return 0.0
    return round(used / limit * 100, 1)


def _state(pct: float) -> str:
    if pct >= 100:
        return "exceeded"
    if pct >= 90:
        return "danger"
    if pct >= 80:
        return "warning"
    return "normal"


def _compute_status(limits: dict, usage: dict, enforced: bool) -> dict:
    """Ráp tình trạng quota từ hạn mức + lượt dùng đã tính sẵn (dùng chung 1 user / batch)."""
    pct = {
        "cost": _pct(usage["cost"], limits["cost"]),
        "tokens": _pct(usage["tokens"], limits["tokens"]),
        "lessons": _pct(usage["lessons"], limits["lessons"]),
    }
    worst_dim = max(pct, key=pct.get)
    worst_pct = pct[worst_dim]
    return {
        "limits": {k: limits[k] for k in ("cost", "tokens", "lessons")},
        "usage": usage,
        "pct": pct,
        "worst_dim": worst_dim,
        "worst_pct": worst_pct,
        "state": _state(worst_pct),
        "has_override": limits["has_override"],
        "enforced": enforced,
    }


def status(db: Session, user_id: int) -> dict:
    """Tình trạng quota đầy đủ của user: hạn mức + đã dùng + % từng chiều + trạng thái tổng."""
    limits = effective_limits(db, user_id)
    usage = current_usage(db, user_id)
    return _compute_status(limits, usage, get_settings().quota_enforce)


def status_all(db: Session, user_ids: list[int] | None = None) -> dict[int, dict]:
    """Tình trạng quota của user trong vài query (cho trang Người dùng + cảnh báo).

    Thay cho việc gọi `status()` từng user (N×~4 query). Gom: 1 query override, 1 query
    cost/token tháng, 1 query số giáo án tháng, 1 query danh sách user.
    `user_ids`: chỉ tính cho user của TRANG hiện tại (phân trang admin) -> mỗi aggregation
    thêm `WHERE ... IN (ids)` để không quét toàn bộ usage_events.
    """
    if user_ids is not None and not user_ids:
        return {}
    settings = get_settings()
    enforced = settings.quota_enforce
    month = month_start_utc()
    default = {
        "cost": _nz(settings.quota_default_cost_usd),
        "tokens": _nz(settings.quota_default_tokens),
        "lessons": _nz(settings.quota_default_lessons),
    }

    override_stmt = select(UserQuota)
    if user_ids is not None:
        override_stmt = override_stmt.where(UserQuota.user_id.in_(user_ids))
    overrides: dict[int, dict] = {}
    for row in db.scalars(override_stmt):
        if row.enabled:
            overrides[row.user_id] = {
                "cost": _nz(row.monthly_cost_limit),
                "tokens": _nz(row.monthly_token_limit),
                "lessons": _nz(row.monthly_lesson_limit),
            }

    cost_stmt = (
        select(
            UsageEvent.user_id,
            func.coalesce(func.sum(UsageEvent.cost_usd), 0.0),
            func.coalesce(func.sum(UsageEvent.total_tokens), 0),
        )
        .where(UsageEvent.user_id.is_not(None), UsageEvent.created_at >= month)
        .group_by(UsageEvent.user_id)
    )
    lessons_stmt = (
        select(LessonProject.owner_id, func.count(LessonProject.id))
        .where(LessonProject.created_at >= month)
        .group_by(LessonProject.owner_id)
    )
    if user_ids is not None:
        cost_stmt = cost_stmt.where(UsageEvent.user_id.in_(user_ids))
        lessons_stmt = lessons_stmt.where(LessonProject.owner_id.in_(user_ids))

    cost_tok = {
        uid: (float(c), int(t)) for uid, c, t in db.execute(cost_stmt).all()
    }
    lessons_by = {uid: int(n) for uid, n in db.execute(lessons_stmt).all()}

    ids_iter = user_ids if user_ids is not None else db.scalars(select(User.id))
    out: dict[int, dict] = {}
    for uid in ids_iter:
        limits = dict(overrides.get(uid, default))
        limits["has_override"] = uid in overrides
        cost, tokens = cost_tok.get(uid, (0.0, 0))
        usage = {"cost": round(cost, 4), "tokens": tokens, "lessons": lessons_by.get(uid, 0)}
        out[uid] = _compute_status(limits, usage, enforced)
    return out


def alerts(db: Session, *, threshold: float = 80.0) -> list[dict]:
    """Cảnh báo cho Dashboard: user đạt/vượt ngưỡng hạn mức (mặc định ≥80%).

    Chỉ ý nghĩa khi có ít nhất 1 chiều hạn mức được đặt (env hoặc override). Trả list dict
    {level, message, link} khớp định dạng cảnh báo dashboard.
    """
    emails = {uid: email for uid, email in db.execute(select(User.id, User.email)).all()}
    out: list[dict] = []
    for uid, st in status_all(db).items():
        if st["worst_pct"] < threshold:
            continue
        level = "critical" if st["state"] in ("danger", "exceeded") else "warning"
        verb = "đã vượt" if st["state"] == "exceeded" else "gần hết"
        email = emails.get(uid, "")
        out.append(
            {
                "level": level,
                "message": f"{email} {verb} hạn mức ({st['worst_pct']:.0f}% {_DIM_LABEL.get(st['worst_dim'], st['worst_dim'])})",
                "link": f"/admin/users/{uid}",
            }
        )
    return out


def over_limit(db: Session, user_id: int, *, force: bool = False) -> str | None:
    """Trả message tiếng Việt nếu user ĐÃ vượt hạn mức VÀ enforce đang bật; ngược lại None.

    Caller (dependency) dùng để chặn sinh bằng HTTP 429. ``force=True`` chặn bất kể
    QUOTA_ENFORCE — dùng cho acc demo tự tạo (hạn mức cứng, bảo vệ ngân sách LLM).
    """
    if not force and not get_settings().quota_enforce:
        return None
    st = status(db, user_id)
    if st["state"] != "exceeded":
        return None
    dim = st["worst_dim"]
    label = _DIM_LABEL.get(dim, dim)
    used = st["usage"][dim]
    limit = st["limits"][dim]
    return (
        f"Đã vượt hạn mức {label} tháng này ({used}/{limit}). "
        "Liên hệ quản trị viên để nâng hạn mức."
    )
