"""Tổng hợp số liệu vận hành cho dashboard admin (usage_events + projects).

Mốc thời gian theo NGÀY GIỜ VIỆT NAM (UTC+7) nhưng so sánh ở UTC naive để khớp created_at
đã lưu. Percentile latency tính trong Python (nhỏ, đủ cho quy mô hiện tại) để chạy được cả
SQLite lẫn Postgres.
"""
from __future__ import annotations

import calendar
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.models.db_models import LessonProject, UsageEvent, User

_VN_OFFSET = timedelta(hours=7)

# Số baseline mục tiêu để so trên dashboard (chỉnh tùy kỳ vọng vận hành).
BASELINES = {
    "latency_p95_ms": 45000,   # bước sinh AI nặng ~40-60s -> mốc 45s
    "success_rate": 0.95,      # tỉ lệ gọi LLM thành công mong muốn
    "mock_rate": 0.05,         # rơi mock càng thấp càng tốt
    "cost_per_gen_usd": 0.03,  # chi phí mỗi lượt sinh mong muốn
}


def _utc_now_naive() -> datetime:
    # naive UTC để so khớp created_at (DateTime không tz) trên cả SQLite lẫn Postgres.
    return datetime.now(UTC).replace(tzinfo=None)


def _start_of_today_utc() -> datetime:
    now_vn = _utc_now_naive() + _VN_OFFSET
    vn_start = now_vn.replace(hour=0, minute=0, second=0, microsecond=0)
    return vn_start - _VN_OFFSET


def _start_of_month_utc() -> datetime:
    now_vn = _utc_now_naive() + _VN_OFFSET
    vn_start = now_vn.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return vn_start - _VN_OFFSET


def today_start_utc() -> datetime:
    """Mốc UTC của đầu ngày hôm nay theo giờ VN (dùng chung cho route admin)."""
    return _start_of_today_utc()


def month_start_utc() -> datetime:
    """Mốc UTC của đầu tháng theo giờ VN (dùng chung cho quota)."""
    return _start_of_month_utc()


def _percentile(values: list[int], pct: float) -> int:
    if not values:
        return 0
    ordered = sorted(values)
    k = max(0, min(len(ordered) - 1, int(round((pct / 100) * (len(ordered) - 1)))))
    return int(ordered[k])


def overview(db: Session) -> dict:
    today = _start_of_today_utc()
    month = _start_of_month_utc()

    users_total = db.scalar(select(func.count(User.id))) or 0
    projects_total = db.scalar(select(func.count(LessonProject.id))) or 0
    projects_today = (
        db.scalar(
            select(func.count(LessonProject.id)).where(
                LessonProject.created_at >= today
            )
        )
        or 0
    )

    calls_total = db.scalar(select(func.count(UsageEvent.id))) or 0
    calls_ok = (
        db.scalar(select(func.count(UsageEvent.id)).where(UsageEvent.ok.is_(True))) or 0
    )
    calls_mock = (
        db.scalar(
            select(func.count(UsageEvent.id)).where(UsageEvent.used_mock.is_(True))
        )
        or 0
    )
    calls_real_today = (
        db.scalar(
            select(func.count(UsageEvent.id)).where(
                UsageEvent.created_at >= today,
                UsageEvent.used_mock.is_(False),
                UsageEvent.ok.is_(True),
            )
        )
        or 0
    )
    # Số "lượt sinh" THẬT trong tháng = số project distinct có call thật (1 giáo án ~3-4 call).
    # Dùng để tính cost MỖI GIÁO ÁN (không phải mỗi call) cho khớp baseline cost_per_gen.
    gens_real_month = (
        db.scalar(
            select(func.count(func.distinct(UsageEvent.project_id))).where(
                UsageEvent.created_at >= month,
                UsageEvent.used_mock.is_(False),
                UsageEvent.ok.is_(True),
                UsageEvent.project_id.is_not(None),
            )
        )
        or 0
    )

    tokens_today = (
        db.scalar(
            select(
                func.coalesce(
                    func.sum(UsageEvent.input_tokens + UsageEvent.output_tokens), 0
                )
            ).where(UsageEvent.created_at >= today)
        )
        or 0
    )
    cost_today = (
        db.scalar(
            select(func.coalesce(func.sum(UsageEvent.cost_usd), 0.0)).where(
                UsageEvent.created_at >= today
            )
        )
        or 0.0
    )
    cost_month = (
        db.scalar(
            select(func.coalesce(func.sum(UsageEvent.cost_usd), 0.0)).where(
                UsageEvent.created_at >= month
            )
        )
        or 0.0
    )

    # Latency của các lượt gọi THẬT thành công (30 ngày gần nhất) -> p50/p95 trong Python.
    cutoff = _utc_now_naive() - timedelta(days=30)
    latencies = list(
        db.scalars(
            select(UsageEvent.latency_ms).where(
                UsageEvent.ok.is_(True),
                UsageEvent.used_mock.is_(False),
                UsageEvent.latency_ms > 0,
                UsageEvent.created_at >= cutoff,
            )
        )
    )

    success_rate = (calls_ok / calls_total) if calls_total else 1.0
    mock_rate = (calls_mock / calls_total) if calls_total else 0.0
    # Chi phí trung bình mỗi GIÁO ÁN (lượt sinh) THẬT trong tháng = tổng cost / số project
    # distinct (KHÔNG chia cho số call — 1 giáo án gồm nhiều call, chia call sẽ ra ~1/3 thực tế).
    cost_per_gen = (cost_month / gens_real_month) if gens_real_month else 0.0

    return {
        "users_total": users_total,
        "projects_total": projects_total,
        "projects_today": projects_today,
        "llm_calls_total": calls_total,
        "llm_calls_today": calls_real_today,
        "tokens_today": int(tokens_today),
        "cost_today_usd": round(float(cost_today), 4),
        "cost_month_usd": round(float(cost_month), 4),
        "success_rate": round(success_rate, 4),
        "mock_rate": round(mock_rate, 4),
        "latency_p50_ms": _percentile(latencies, 50),
        "latency_p95_ms": _percentile(latencies, 95),
        "cost_per_gen_usd": round(cost_per_gen, 4),
        "baselines": BASELINES,
    }


def _email_map(db: Session) -> dict[int, str]:
    return {uid: email for uid, email in db.execute(select(User.id, User.email)).all()}


def errors_overview(db: Session) -> dict:
    """KPI lỗi & độ trễ + phân loại error_type (trang /admin/ai/errors)."""
    real_calls = (
        db.scalar(
            select(func.count(UsageEvent.id)).where(UsageEvent.used_mock.is_(False))
        )
        or 0
    )
    error_calls = (
        db.scalar(select(func.count(UsageEvent.id)).where(UsageEvent.ok.is_(False))) or 0
    )
    last_24h = _utc_now_naive() - timedelta(hours=24)
    errors_24h = (
        db.scalar(
            select(func.count(UsageEvent.id)).where(
                UsageEvent.ok.is_(False), UsageEvent.created_at >= last_24h
            )
        )
        or 0
    )

    def _count_type(t: str) -> int:
        return (
            db.scalar(
                select(func.count(UsageEvent.id)).where(UsageEvent.error_type == t)
            )
            or 0
        )

    cutoff = _utc_now_naive() - timedelta(days=30)
    latencies = list(
        db.scalars(
            select(UsageEvent.latency_ms).where(
                UsageEvent.ok.is_(True),
                UsageEvent.used_mock.is_(False),
                UsageEvent.latency_ms > 0,
                UsageEvent.created_at >= cutoff,
            )
        )
    )

    by_type = [
        {"error_type": t or "unknown", "count": c}
        for t, c in db.execute(
            select(UsageEvent.error_type, func.count(UsageEvent.id))
            .where(UsageEvent.ok.is_(False))
            .group_by(UsageEvent.error_type)
            .order_by(func.count(UsageEvent.id).desc())
        ).all()
    ]

    return {
        "real_calls": real_calls,
        "error_calls": error_calls,
        "error_rate": round(error_calls / real_calls, 4) if real_calls else 0.0,
        "errors_24h": errors_24h,
        "timeout_rate": round(_count_type("timeout") / real_calls, 4) if real_calls else 0.0,
        "invalid_json_rate": round(_count_type("invalid_json") / real_calls, 4)
        if real_calls
        else 0.0,
        "latency_p50_ms": _percentile(latencies, 50),
        "latency_p95_ms": _percentile(latencies, 95),
        "latency_p99_ms": _percentile(latencies, 99),
        "by_type": by_type,
        "baselines": BASELINES,
    }


def costs_overview(db: Session) -> dict:
    """KPI chi phí + phân tích theo model/user/tác vụ + top giáo án (trang /admin/ai/costs)."""
    today = _start_of_today_utc()
    month = _start_of_month_utc()

    cost_today = (
        db.scalar(
            select(func.coalesce(func.sum(UsageEvent.cost_usd), 0.0)).where(
                UsageEvent.created_at >= today
            )
        )
        or 0.0
    )
    cost_month = (
        db.scalar(
            select(func.coalesce(func.sum(UsageEvent.cost_usd), 0.0)).where(
                UsageEvent.created_at >= month
            )
        )
        or 0.0
    )
    cost_total = (
        db.scalar(select(func.coalesce(func.sum(UsageEvent.cost_usd), 0.0))) or 0.0
    )
    real_ok_calls = (
        db.scalar(
            select(func.count(UsageEvent.id)).where(
                UsageEvent.used_mock.is_(False), UsageEvent.ok.is_(True)
            )
        )
        or 0
    )
    distinct_lessons = (
        db.scalar(
            select(func.count(func.distinct(UsageEvent.project_id))).where(
                UsageEvent.project_id.is_not(None)
            )
        )
        or 0
    )

    # Dự báo tuyến tính: cost_tháng / ngày đã qua × số ngày trong tháng (theo giờ VN).
    now = _utc_now_naive() + _VN_OFFSET
    day_of_month = now.day
    days_in_month = calendar.monthrange(now.year, now.month)[1]
    forecast = (cost_month / day_of_month) * days_in_month if day_of_month else 0.0

    by_model = [
        {
            "model": m or "—",
            "calls": c,
            "tokens": int(t),
            "cost_usd": round(float(co), 4),
        }
        for m, c, t, co in db.execute(
            select(
                UsageEvent.model,
                func.count(UsageEvent.id),
                func.coalesce(func.sum(UsageEvent.total_tokens), 0),
                func.coalesce(func.sum(UsageEvent.cost_usd), 0.0),
            )
            .where(UsageEvent.used_mock.is_(False))
            .group_by(UsageEvent.model)
            .order_by(func.coalesce(func.sum(UsageEvent.cost_usd), 0.0).desc())
        ).all()
    ]

    emails = _email_map(db)
    by_user = [
        {
            "user_id": uid,
            "email": emails.get(uid, "—"),
            "calls": c,
            "cost_usd": round(float(co), 4),
        }
        for uid, c, co in db.execute(
            select(
                UsageEvent.user_id,
                func.count(UsageEvent.id),
                func.coalesce(func.sum(UsageEvent.cost_usd), 0.0),
            )
            .where(UsageEvent.user_id.is_not(None))
            .group_by(UsageEvent.user_id)
            .order_by(func.coalesce(func.sum(UsageEvent.cost_usd), 0.0).desc())
            .limit(20)
        ).all()
    ]

    by_operation = [
        {"operation": k or "—", "calls": c, "cost_usd": round(float(co), 4)}
        for k, c, co in db.execute(
            select(
                UsageEvent.kind,
                func.count(UsageEvent.id),
                func.coalesce(func.sum(UsageEvent.cost_usd), 0.0),
            )
            .group_by(UsageEvent.kind)
            .order_by(func.coalesce(func.sum(UsageEvent.cost_usd), 0.0).desc())
        ).all()
    ]

    top_rows = db.execute(
        select(
            UsageEvent.project_id,
            func.count(UsageEvent.id),
            func.coalesce(func.sum(UsageEvent.cost_usd), 0.0),
        )
        .where(UsageEvent.project_id.is_not(None))
        .group_by(UsageEvent.project_id)
        .order_by(func.coalesce(func.sum(UsageEvent.cost_usd), 0.0).desc())
        .limit(10)
    ).all()
    proj_ids = [r[0] for r in top_rows]
    projects = (
        {p.id: p for p in db.scalars(select(LessonProject).where(LessonProject.id.in_(proj_ids)))}
        if proj_ids
        else {}
    )
    top_lessons = []
    for pid, c, co in top_rows:
        p = projects.get(pid)
        top_lessons.append(
            {
                "project_id": pid,
                "title": p.title if p else f"#{pid}",
                "owner_email": emails.get(p.owner_id, "—") if p else "—",
                "calls": c,
                "cost_usd": round(float(co), 4),
            }
        )

    return {
        "cost_today_usd": round(float(cost_today), 4),
        "cost_month_usd": round(float(cost_month), 4),
        "forecast_month_usd": round(float(forecast), 4),
        "cost_per_call_usd": round(cost_total / real_ok_calls, 6) if real_ok_calls else 0.0,
        "cost_per_lesson_usd": round(cost_total / distinct_lessons, 6)
        if distinct_lessons
        else 0.0,
        "by_model": by_model,
        "by_user": by_user,
        "by_operation": by_operation,
        "top_lessons": top_lessons,
    }


def _range_window(key: str) -> tuple[datetime, datetime, datetime, datetime]:
    """(since, until, prev_since, prev_until) cho preset khoảng thời gian."""
    now = _utc_now_naive()
    if key == "today":
        since = _start_of_today_utc()
    elif key == "30d":
        since = now - timedelta(days=30)
    elif key == "month":
        since = _start_of_month_utc()
    else:  # mặc định 7 ngày
        since = now - timedelta(days=7)
    until = now
    length = until - since
    return since, until, since - length, since


def _window_summary(db: Session, since: datetime, until: datetime) -> dict:
    """Các chỉ số trong cửa sổ [since, until)."""

    def _count(*conds) -> int:
        return db.scalar(select(func.count(UsageEvent.id)).where(*conds)) or 0

    win = (UsageEvent.created_at >= since, UsageEvent.created_at < until)
    real_calls = _count(*win, UsageEvent.used_mock.is_(False))
    ok_calls = _count(*win, UsageEvent.used_mock.is_(False), UsageEvent.ok.is_(True))
    err_calls = _count(*win, UsageEvent.ok.is_(False))
    mock_calls = _count(*win, UsageEvent.used_mock.is_(True))
    total_calls = _count(*win)

    tokens = (
        db.scalar(
            select(func.coalesce(func.sum(UsageEvent.total_tokens), 0)).where(*win)
        )
        or 0
    )
    cost = (
        db.scalar(select(func.coalesce(func.sum(UsageEvent.cost_usd), 0.0)).where(*win))
        or 0.0
    )

    ev_users = set(
        db.scalars(
            select(UsageEvent.user_id).where(*win, UsageEvent.user_id.is_not(None))
        )
    )
    les_owners = set(
        db.scalars(
            select(LessonProject.owner_id).where(
                LessonProject.created_at >= since, LessonProject.created_at < until
            )
        )
    )
    lessons = (
        db.scalar(
            select(func.count(LessonProject.id)).where(
                LessonProject.created_at >= since, LessonProject.created_at < until
            )
        )
        or 0
    )

    latencies = list(
        db.scalars(
            select(UsageEvent.latency_ms).where(
                *win,
                UsageEvent.ok.is_(True),
                UsageEvent.used_mock.is_(False),
                UsageEvent.latency_ms > 0,
            )
        )
    )

    return {
        "active_users": len(ev_users | les_owners),
        "lessons": lessons,
        "tokens": int(tokens),
        "cost_usd": round(float(cost), 4),
        "llm_calls": total_calls,
        "success_rate": round(ok_calls / real_calls, 4) if real_calls else 1.0,
        "error_rate": round(err_calls / real_calls, 4) if real_calls else 0.0,
        "mock_rate": round(mock_calls / total_calls, 4) if total_calls else 0.0,
        "cost_per_call_usd": round(float(cost) / ok_calls, 6) if ok_calls else 0.0,
        "cost_per_lesson_usd": round(float(cost) / lessons, 6) if lessons else 0.0,
        "latency_p50_ms": _percentile(latencies, 50),
        "latency_p95_ms": _percentile(latencies, 95),
    }


def _build_alerts(summary: dict, comparison: dict) -> list[dict]:
    """Cảnh báo dựa trên baseline + so sánh kỳ trước (mục 3.5)."""
    alerts: list[dict] = []
    if summary["latency_p95_ms"] > BASELINES["latency_p95_ms"]:
        alerts.append({
            "level": "warning",
            "message": f"Độ trễ p95 {summary['latency_p95_ms'] / 1000:.1f}s vượt mục tiêu",
            "link": "/admin/ai/errors",
        })
    if summary["mock_rate"] > BASELINES["mock_rate"]:
        alerts.append({
            "level": "warning",
            "message": f"Tỉ lệ rơi mock {summary['mock_rate'] * 100:.0f}% cao hơn mục tiêu",
            "link": "/admin/ai/usage",
        })
    if summary["llm_calls"] > 0 and summary["success_rate"] < BASELINES["success_rate"]:
        alerts.append({
            "level": "critical",
            "message": f"Tỉ lệ thành công {summary['success_rate'] * 100:.0f}% dưới mục tiêu",
            "link": "/admin/ai/errors",
        })
    prev_cost = comparison["cost_usd"]
    if prev_cost > 0 and summary["cost_usd"] > prev_cost * 1.5:
        pct_up = (summary["cost_usd"] / prev_cost - 1) * 100
        alerts.append({
            "level": "warning",
            "message": f"Chi phí tăng {pct_up:.0f}% so với kỳ trước",
            "link": "/admin/ai/costs",
        })
    return alerts


def dashboard(db: Session, range_key: str = "7d") -> dict:
    """Tổng hợp Dashboard theo khoảng thời gian + so sánh kỳ trước + cảnh báo."""
    since, until, prev_since, prev_until = _range_window(range_key)
    summary = _window_summary(db, since, until)
    comparison = _window_summary(db, prev_since, prev_until)
    return {
        "range": range_key,
        "summary": summary,
        "comparison": comparison,
        "alerts": _build_alerts(summary, comparison),
        "baselines": BASELINES,
    }


def timeseries(db: Session, range_key: str = "7d") -> list[dict]:
    """Chuỗi theo NGÀY (giờ VN): giáo án, user hoạt động, token, cost."""
    since, until, _, _ = _range_window(range_key)
    start_day = (since + _VN_OFFSET).date()
    end_day = (until + _VN_OFFSET).date()
    days = []
    d = start_day
    while d <= end_day:
        days.append(d)
        d += timedelta(days=1)

    lessons_b = {day: 0 for day in days}
    tokens_b = {day: 0 for day in days}
    cost_b = {day: 0.0 for day in days}
    users_b: dict = {day: set() for day in days}

    for (created,) in db.execute(
        select(LessonProject.created_at).where(
            LessonProject.created_at >= since, LessonProject.created_at < until
        )
    ):
        day = (created + _VN_OFFSET).date()
        if day in lessons_b:
            lessons_b[day] += 1

    for uid, created, tot, cost in db.execute(
        select(
            UsageEvent.user_id,
            UsageEvent.created_at,
            UsageEvent.total_tokens,
            UsageEvent.cost_usd,
        ).where(UsageEvent.created_at >= since, UsageEvent.created_at < until)
    ):
        day = (created + _VN_OFFSET).date()
        if day in tokens_b:
            tokens_b[day] += int(tot or 0)
            cost_b[day] += float(cost or 0.0)
            if uid:
                users_b[day].add(uid)

    return [
        {
            "date": day.isoformat(),
            "lessons": lessons_b[day],
            "active_users": len(users_b[day]),
            "tokens": tokens_b[day],
            "cost": round(cost_b[day], 4),
        }
        for day in days
    ]


def list_usage_events(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 50,
    user_id: int | None = None,
    model: str | None = None,
    ok: bool | None = None,
    used_mock: bool | None = None,
    estimated: bool | None = None,
) -> tuple[int, list[UsageEvent]]:
    """Liệt kê usage_events (mới nhất trước) + tổng số, có lọc + phân trang."""
    conds = []
    if user_id is not None:
        conds.append(UsageEvent.user_id == user_id)
    if model:
        conds.append(UsageEvent.model == model)
    if ok is not None:
        conds.append(UsageEvent.ok.is_(ok))
    if used_mock is not None:
        conds.append(UsageEvent.used_mock.is_(used_mock))
    if estimated is not None:
        conds.append(UsageEvent.tokens_estimated.is_(estimated))

    count_stmt = select(func.count(UsageEvent.id))
    if conds:
        count_stmt = count_stmt.where(*conds)
    total = db.scalar(count_stmt) or 0

    page = max(1, page)
    page_size = max(1, min(page_size, 200))
    stmt = select(UsageEvent).order_by(UsageEvent.created_at.desc())
    if conds:
        stmt = stmt.where(*conds)
    stmt = stmt.limit(page_size).offset((page - 1) * page_size)
    return total, list(db.scalars(stmt))


def by_user(db: Session, user_ids: list[int] | None = None) -> dict[int, dict]:
    """Map user_id -> {tokens_total, cost_total, cost_month}. (Số giáo án lấy riêng từ
    repositories để dùng chung với trang quản lý user.)

    `user_ids`: chỉ gom cho user của TRANG hiện tại (phân trang admin) -> aggregation thêm
    `WHERE user_id IN (ids)` để không quét toàn bộ usage_events mỗi lần mở trang.
    """
    if user_ids is not None and not user_ids:
        return {}
    month = _start_of_month_utc()

    total_stmt = (
        select(
            UsageEvent.user_id,
            func.coalesce(
                func.sum(UsageEvent.input_tokens + UsageEvent.output_tokens), 0
            ),
            func.coalesce(func.sum(UsageEvent.cost_usd), 0.0),
        )
        .where(UsageEvent.user_id.is_not(None))
        .group_by(UsageEvent.user_id)
    )
    month_stmt = (
        select(
            UsageEvent.user_id,
            func.coalesce(func.sum(UsageEvent.cost_usd), 0.0),
        )
        .where(UsageEvent.user_id.is_not(None), UsageEvent.created_at >= month)
        .group_by(UsageEvent.user_id)
    )
    if user_ids is not None:
        total_stmt = total_stmt.where(UsageEvent.user_id.in_(user_ids))
        month_stmt = month_stmt.where(UsageEvent.user_id.in_(user_ids))

    rows = db.execute(total_stmt).all()
    month_rows = db.execute(month_stmt).all()
    month_cost = {uid: float(c) for uid, c in month_rows}

    out: dict[int, dict] = {}
    for uid, tokens, cost in rows:
        out[int(uid)] = {
            "tokens_total": int(tokens),
            "cost_total_usd": round(float(cost), 4),
            "cost_month_usd": round(month_cost.get(uid, 0.0), 4),
        }
    return out
