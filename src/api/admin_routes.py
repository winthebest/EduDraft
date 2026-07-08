"""Admin routes: quản lý user (chỉ admin). Liệt kê, đổi vai trò, khóa/mở, xóa."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy.orm import Session

from src.api.deps import AdminDep, AdminWriteDep, DbDep
from src.models.db_models import AdminAuditLog, LessonProject, SupportMessage, UsageEvent, User
from src.models.schemas import (
    AdminLessonRow,
    AdminProjectOut,
    AdminResourceRow,
    AdminUserContent,
    AuditLogPage,
    AuditLogRow,
    FlagStatRow,
    FlagStatsResponse,
    MessageCounts,
    MessagePage,
    MessageReplyRequest,
    MessageRow,
    MessageStatusUpdate,
    QuotaStatusOut,
    QuotaUpdate,
    UsageEventRow,
    UsageEventsPage,
    UserAdminOut,
    UserAdminPage,
    UserAdminUpdate,
    UserDetailOut,
)
from src.services import audit, metrics, quota
from src.storage import repositories

router = APIRouter(prefix="/admin", tags=["admin"])


def _flag_stat_rows(buckets: dict[str, dict[str, int]]) -> list[FlagStatRow]:
    rows: list[FlagStatRow] = []
    for key, b in buckets.items():
        reviewed = b["checked"] + b["dismissed"]
        rows.append(
            FlagStatRow(
                key=key,
                shown=b["shown"],
                reviewed=reviewed,
                checked=b["checked"],
                dismissed=b["dismissed"],
                dismissed_rate=round(b["dismissed"] / reviewed, 3) if reviewed else None,
            )
        )
    return sorted(rows, key=lambda r: r.shown, reverse=True)


@router.get("/flag-stats", response_model=FlagStatsResponse)
async def flag_stats(db: DbDep, admin: AdminDep) -> FlagStatsResponse:
    """Tổng hợp nhãn 'Cần rà soát' toàn hệ -> dismissed_rate theo kind/source.

    'Đồng hồ' precision cho tầng rọi: nhóm/loại nào bị GV bỏ qua nhiều = hay báo thừa,
    cần siết ngưỡng (deterministic) hoặc chỉnh prompt (annotator AI).
    """
    raw = repositories.flag_feedback_stats(db)
    by_kind = _flag_stat_rows(raw["by_kind"])
    return FlagStatsResponse(
        total_flags=raw["total_flags"],
        total_reviewed=sum(r.reviewed for r in by_kind),
        by_kind=by_kind,
        by_source=_flag_stat_rows(raw["by_source"]),
    )


def _to_admin_out(
    db: Session,
    user: User,
    *,
    usage: dict | None = None,
    today: datetime | None = None,
    quota_st: dict | None = None,
    project_count: int | None = None,
    projects_today: int | None = None,
) -> UserAdminOut:
    usage = usage or {}
    quota_st = quota_st or {}
    if project_count is None:
        project_count = repositories.count_projects_for_user(db, user.id)
    if projects_today is None:
        projects_today = repositories.count_projects_today_for_user(db, user.id, today) if today is not None else 0
    return UserAdminOut(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
        project_count=project_count,
        projects_today=projects_today,
        tokens_total=usage.get("tokens_total", 0),
        cost_month_usd=usage.get("cost_month_usd", 0.0),
        quota_state=quota_st.get("state", "normal"),
        quota_pct=quota_st.get("worst_pct", 0.0),
    )


def _to_event_row(e: UsageEvent, emails: dict[int, str]) -> UsageEventRow:
    return UsageEventRow(
        id=e.id,
        created_at=e.created_at,
        request_id=e.request_id,
        user_id=e.user_id,
        user_email=emails.get(e.user_id, ""),
        project_id=e.project_id,
        kind=e.kind,
        provider=e.provider,
        model=e.model,
        input_tokens=e.input_tokens,
        output_tokens=e.output_tokens,
        total_tokens=e.total_tokens,
        tokens_estimated=e.tokens_estimated,
        latency_ms=e.latency_ms,
        cost_usd=e.cost_usd,
        used_mock=e.used_mock,
        ok=e.ok,
        error_type=e.error_type,
    )


def _to_audit_row(log: AdminAuditLog, emails: dict[int, str]) -> AuditLogRow:
    return AuditLogRow(
        id=log.id,
        created_at=log.created_at,
        actor_user_id=log.actor_user_id,
        actor_email=emails.get(log.actor_user_id, ""),
        action=log.action,
        target_type=log.target_type,
        target_id=log.target_id,
        before_data=log.before_data or {},
        after_data=log.after_data or {},
        success=log.success,
    )


def _to_lesson_row(p: LessonProject, owner: User | None, mat_counts: dict) -> AdminLessonRow:
    return AdminLessonRow(
        id=p.id,
        title=p.title,
        owner_id=p.owner_id,
        owner_name=owner.display_name if owner else "",
        owner_email=owner.email if owner else "",
        grade_level=p.grade_level,
        unit_topic=p.unit_topic,
        status=p.status,
        material_count=mat_counts.get(p.id, 0),
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


@router.get("/users", response_model=UserAdminPage)
async def list_users(
    db: DbDep,
    admin: AdminDep,
    q: str = "",
    role: str | None = None,
    active: bool | None = None,
    page: int = 1,
    page_size: int = 25,
) -> UserAdminPage:
    """Trang người dùng (admin): lọc theo cột (q/role/active) + phân trang phía server.

    Số liệu dẫn xuất (usage/quota/số giáo án) chỉ gom cho user của TRANG hiện tại nên
    không quét toàn bộ usage_events mỗi lần mở trang.
    """
    role = role if role in ("user", "admin", "admin_viewer") else None
    total, users = repositories.list_users_page(
        db, q=q.strip(), role=role, is_active=active, page=page, page_size=page_size
    )
    user_ids = [u.id for u in users]

    today = metrics.today_start_utc()
    usage_map = metrics.by_user(db, user_ids)
    counts = repositories.project_counts_by_user(db, user_ids)
    counts_today = repositories.project_counts_today_by_user(db, today, user_ids)
    quota_map = quota.status_all(db, user_ids)
    items = [
        _to_admin_out(
            db,
            u,
            usage=usage_map.get(u.id),
            today=today,
            quota_st=quota_map.get(u.id),
            project_count=counts.get(u.id, 0),
            projects_today=counts_today.get(u.id, 0),
        )
        for u in users
    ]
    return UserAdminPage(total=total, page=page, page_size=page_size, items=items)


@router.get("/metrics/overview")
async def metrics_overview(db: DbDep, admin: AdminDep) -> dict:
    """Số liệu tổng quan hệ thống (hôm nay/tháng) cho dashboard admin."""
    return metrics.overview(db)


@router.get("/metrics/dashboard")
async def metrics_dashboard(db: DbDep, admin: AdminDep, range: str = "7d") -> dict:
    """Dữ liệu dashboard theo khoảng ``range`` + ghép cảnh báo hạn mức user."""
    data = metrics.dashboard(db, range)
    # Ghép cảnh báo hạn mức (user gần/đã vượt) vào danh sách cảnh báo vận hành.
    data["alerts"] = data.get("alerts", []) + quota.alerts(db)
    return data


@router.get("/metrics/timeseries")
async def metrics_timeseries(db: DbDep, admin: AdminDep, range: str = "7d") -> list[dict]:
    """Chuỗi thời gian dùng/chi phí theo ``range`` để vẽ biểu đồ."""
    return metrics.timeseries(db, range)


@router.get("/ai/errors")
async def ai_errors(db: DbDep, admin: AdminDep) -> dict:
    """Thống kê lỗi LLM (loại lỗi, tỷ lệ) cho trang giám sát AI."""
    return metrics.errors_overview(db)


@router.get("/ai/costs")
async def ai_costs(db: DbDep, admin: AdminDep) -> dict:
    """Thống kê chi phí LLM theo model/nhà cung cấp."""
    return metrics.costs_overview(db)


@router.get("/ai/usage/events", response_model=UsageEventsPage)
async def usage_events(
    db: DbDep,
    admin: AdminDep,
    page: int = 1,
    page_size: int = 50,
    user_id: int | None = None,
    model: str | None = None,
    ok: bool | None = None,
    mock: bool | None = None,
    estimated: bool | None = None,
) -> UsageEventsPage:
    """Bảng chi tiết từng lượt gọi LLM (nền cho trang Sử dụng AI / Lỗi & độ trễ)."""
    total, rows = metrics.list_usage_events(
        db,
        page=page,
        page_size=page_size,
        user_id=user_id,
        model=model,
        ok=ok,
        used_mock=mock,
        estimated=estimated,
    )
    emails = {u.id: u.email for u in repositories.list_users(db)}
    items = [_to_event_row(e, emails) for e in rows]
    return UsageEventsPage(total=total, page=page, page_size=page_size, items=items)


@router.get("/audit-logs", response_model=AuditLogPage)
async def audit_logs(db: DbDep, admin: AdminDep, page: int = 1, page_size: int = 50) -> AuditLogPage:
    """Nhật ký quản trị (mục 11)."""
    total, rows = repositories.list_audit_logs(db, page=page, page_size=page_size)
    emails = {u.id: u.email for u in repositories.list_users(db)}
    items = [_to_audit_row(r, emails) for r in rows]
    return AuditLogPage(total=total, page=page, page_size=page_size, items=items)


def _message_row(m: SupportMessage, emails: dict[int, str]) -> MessageRow:
    return MessageRow(
        id=m.id,
        kind=m.kind,
        category=m.category,
        email=m.email,
        content=m.content,
        status=m.status,
        user_id=m.user_id,
        user_email=emails.get(m.user_id, "") if m.user_id else "",
        created_at=m.created_at,
        reply=m.reply or "",
        replied_at=m.replied_at,
    )


@router.get("/messages", response_model=MessagePage)
async def list_messages(
    db: DbDep,
    admin: AdminDep,
    kind: str | None = None,
    archived: bool = False,
    page: int = 1,
    page_size: int = 50,
) -> MessagePage:
    """Hộp thư Hỗ trợ & Góp ý từ người dùng (kind: support|feedback; archived=True -> Kho)."""
    total, rows = repositories.list_messages(db, kind=kind, archived=archived, page=page, page_size=page_size)
    emails = {u.id: u.email for u in repositories.list_users(db)}
    items = [_message_row(m, emails) for m in rows]
    counts = MessageCounts(**repositories.message_counts(db))
    return MessagePage(total=total, page=page, page_size=page_size, items=items, counts=counts)


@router.patch("/messages/{message_id}", response_model=MessageRow)
async def update_message(message_id: int, payload: MessageStatusUpdate, db: DbDep, admin: AdminWriteDep) -> MessageRow:
    """Đánh dấu tin đã đọc / chưa đọc."""
    msg = repositories.get_message(db, message_id)
    if msg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy tin nhắn")
    repositories.update_message_status(db, msg, payload.status)
    emails = {u.id: u.email for u in repositories.list_users(db)}
    return _message_row(msg, emails)


@router.post("/messages/{message_id}/reply", response_model=MessageRow)
async def reply_message(message_id: int, payload: MessageReplyRequest, db: DbDep, admin: AdminWriteDep) -> MessageRow:
    """Admin gửi phản hồi cho 1 tin. Góp ý ẩn danh (không có user_id) thì không trả lời được."""
    msg = repositories.get_message(db, message_id)
    if msg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy tin nhắn")
    if msg.user_id is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Không thể phản hồi tin ẩn danh (không gắn người gửi).",
        )
    repositories.reply_to_message(db, msg, payload.reply)
    emails = {u.id: u.email for u in repositories.list_users(db)}
    return _message_row(msg, emails)


@router.delete("/messages/{message_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_message(message_id: int, db: DbDep, admin: AdminWriteDep) -> Response:
    """Xóa hẳn 1 tin Hỗ trợ/Góp ý."""
    msg = repositories.get_message(db, message_id)
    if msg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy tin nhắn")
    repositories.delete_message(db, msg)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/users/{user_id}", response_model=UserDetailOut)
async def user_detail(user_id: int, db: DbDep, admin: AdminDep) -> UserDetailOut:
    """Chi tiết 1 user: thông tin + giáo án + lượt gọi AI + lịch sử thao tác (mục 5)."""
    user = repositories.get_user_by_id(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy user")

    usage_map = metrics.by_user(db)
    quota_st = quota.status(db, user.id)
    user_out = _to_admin_out(
        db,
        user,
        usage=usage_map.get(user.id),
        today=metrics.today_start_utc(),
        quota_st=quota_st,
    )
    emails = {u.id: u.email for u in repositories.list_users(db)}
    mat_counts = repositories.material_counts_by_project(db)
    lessons = [_to_lesson_row(p, user, mat_counts) for p in repositories.list_projects(db, user.id)]
    _, events = metrics.list_usage_events(db, page=1, page_size=20, user_id=user.id)
    event_rows = [_to_event_row(e, emails) for e in events]
    audit_rows = [_to_audit_row(a, emails) for a in repositories.audit_logs_for_target(db, "user", user.id)]
    last_active = events[0].created_at if events else None
    return UserDetailOut(
        user=user_out,
        last_active=last_active,
        quota=QuotaStatusOut(**quota_st),
        lessons=lessons,
        events=event_rows,
        audit=audit_rows,
    )


@router.get("/users/{user_id}/quota", response_model=QuotaStatusOut)
async def get_quota(user_id: int, db: DbDep, admin: AdminDep) -> QuotaStatusOut:
    """Tình trạng hạn mức tháng của user (hạn mức + đã dùng + %)."""
    user = repositories.get_user_by_id(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy user")
    return QuotaStatusOut(**quota.status(db, user_id))


@router.patch("/users/{user_id}/quota", response_model=QuotaStatusOut)
async def update_quota(user_id: int, payload: QuotaUpdate, db: DbDep, admin: AdminWriteDep) -> QuotaStatusOut:
    """Đặt hạn mức RIÊNG cho user (override mặc định) — ghi audit (mục 11)."""
    user = repositories.get_user_by_id(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy user")
    data = payload.model_dump(exclude_unset=True)
    if not data:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Không có thay đổi nào",
        )

    before = quota.effective_limits(db, user_id)
    repositories.upsert_quota(db, user_id, data)
    after = quota.effective_limits(db, user_id)
    audit.record(
        db,
        actor_id=admin.id,
        action="quota.update",
        target_type="user",
        target_id=user_id,
        before={k: before[k] for k in ("cost", "tokens", "lessons")},
        after={k: after[k] for k in ("cost", "tokens", "lessons")},
    )
    return QuotaStatusOut(**quota.status(db, user_id))


@router.get("/lessons", response_model=list[AdminLessonRow])
async def lessons(db: DbDep, admin: AdminDep, q: str = "") -> list[AdminLessonRow]:
    """Bảng Giáo án: mọi giáo án (mọi user) kèm chủ sở hữu + số học liệu."""
    users = {u.id: u for u in repositories.list_users(db)}
    mat_counts = repositories.material_counts_by_project(db)
    term = q.strip().lower()

    rows: list[AdminLessonRow] = []
    for p in repositories.list_all_projects(db):
        owner = users.get(p.owner_id)
        if term and term not in (p.title or "").lower() and term not in ((owner.email if owner else "").lower()):
            continue
        rows.append(
            AdminLessonRow(
                id=p.id,
                title=p.title,
                owner_id=p.owner_id,
                owner_name=owner.display_name if owner else "",
                owner_email=owner.email if owner else "",
                grade_level=p.grade_level,
                unit_topic=p.unit_topic,
                status=p.status,
                material_count=mat_counts.get(p.id, 0),
                created_at=p.created_at,
                updated_at=p.updated_at,
            )
        )
    return rows


@router.get("/resources", response_model=list[AdminResourceRow])
async def resources(db: DbDep, admin: AdminDep, q: str = "") -> list[AdminResourceRow]:
    """Học liệu: mọi tài liệu nguồn đã upload (mọi user) kèm chủ sở hữu + giáo án."""
    emails = {u.id: u.email for u in repositories.list_users(db)}
    titles = {p.id: p.title for p in repositories.list_all_projects(db)}
    term = q.strip().lower()

    rows: list[AdminResourceRow] = []
    for doc in repositories.list_all_documents(db):
        owner_email = emails.get(doc.owner_id, "")
        if term and term not in (doc.filename or "").lower() and term not in owner_email.lower():
            continue
        rows.append(
            AdminResourceRow(
                id=doc.id,
                filename=doc.filename,
                owner_email=owner_email,
                project_id=doc.project_id,
                project_title=titles.get(doc.project_id, ""),
                size_bytes=len((doc.content or "").encode("utf-8")),
                status=doc.status,
                created_at=doc.created_at,
            )
        )
    return rows


@router.get("/settings")
async def settings(db: DbDep, admin: AdminDep) -> dict:
    """Cài đặt: pricing + baselines hiện hành (xem; sửa qua code/env ở giai đoạn này)."""
    from src.config import get_settings
    from src.services.pricing import all_pricing

    pricing_map, default = all_pricing()
    cfg = get_settings()
    return {
        "pricing": [{"model": m, "input_per_1k": i, "output_per_1k": o} for m, (i, o) in pricing_map.items()],
        "default_pricing": {"input_per_1k": default[0], "output_per_1k": default[1]},
        "baselines": metrics.BASELINES,
        "quota": {
            "enforce": cfg.quota_enforce,
            "default_cost_usd": cfg.quota_default_cost_usd,
            "default_tokens": cfg.quota_default_tokens,
            "default_lessons": cfg.quota_default_lessons,
        },
    }


@router.get("/content", response_model=list[AdminUserContent])
async def content(db: DbDep, admin: AdminDep) -> list[AdminUserContent]:
    """Tổng quan nội dung: mọi user kèm giáo án + số học liệu (Trang chủ admin)."""
    mat_counts = repositories.material_counts_by_project(db)
    by_owner: dict[int, list[LessonProject]] = defaultdict(list)
    for project in repositories.list_all_projects(db):
        by_owner[project.owner_id].append(project)

    result: list[AdminUserContent] = []
    for user in repositories.list_users(db):
        projects = by_owner.get(user.id, [])
        project_outs = [
            AdminProjectOut(
                id=p.id,
                title=p.title,
                status=p.status,
                grade_level=p.grade_level,
                unit_topic=p.unit_topic,
                material_count=mat_counts.get(p.id, 0),
                updated_at=p.updated_at,
            )
            for p in projects
        ]
        result.append(
            AdminUserContent(
                id=user.id,
                email=user.email,
                display_name=user.display_name,
                role=user.role,
                is_active=user.is_active,
                project_count=len(project_outs),
                material_count=sum(po.material_count for po in project_outs),
                projects=project_outs,
            )
        )
    return result


@router.patch("/users/{user_id}", response_model=UserAdminOut)
async def update_user(user_id: int, payload: UserAdminUpdate, db: DbDep, admin: AdminWriteDep) -> UserAdminOut:
    """Cập nhật user (vai trò, khóa/mở...) — chỉ admin có quyền ghi."""
    user = repositories.get_user_by_id(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy user")

    data = payload.model_dump(exclude_none=True)
    if not data:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Không có thay đổi nào",
        )

    # Chặn admin tự khóa hoặc tự bỏ quyền admin của chính mình -> tránh tự mất quyền.
    if user.id == admin.id:
        if data.get("is_active") is False or data.get("role") in ("user", "admin_viewer"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Không thể tự khóa hoặc tự bỏ quyền admin của chính mình",
            )

    before = {"role": user.role, "is_active": user.is_active}
    repositories.update_user(db, user, data)
    after = {"role": user.role, "is_active": user.is_active}
    if "role" in data:
        role_action = {
            "admin": "role.grant",
            "admin_viewer": "role.grant_viewer",
            "user": "role.revoke",
        }.get(data["role"], "role.revoke")
        audit.record(
            db,
            actor_id=admin.id,
            action=role_action,
            target_type="user",
            target_id=user.id,
            before=before,
            after=after,
        )
    if "is_active" in data:
        audit.record(
            db,
            actor_id=admin.id,
            action="user.unlock" if data["is_active"] else "user.lock",
            target_type="user",
            target_id=user.id,
            before=before,
            after=after,
        )
    # Trả về dòng ĐẦY ĐỦ (token/cost/quota) để FE không reset các cột này về 0 sau patch.
    usage_map = metrics.by_user(db)
    return _to_admin_out(
        db,
        user,
        usage=usage_map.get(user.id),
        today=metrics.today_start_utc(),
        quota_st=quota.status(db, user.id),
    )


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(user_id: int, db: DbDep, admin: AdminWriteDep) -> Response:
    """Xóa user + dữ liệu phụ thuộc; chặn admin tự xóa chính mình."""
    user = repositories.get_user_by_id(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy user")
    if user.id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Không thể tự xóa tài khoản admin của chính mình",
        )
    before = {"email": user.email, "role": user.role, "display_name": user.display_name}
    repositories.delete_user(db, user)
    audit.record(
        db,
        actor_id=admin.id,
        action="user.delete",
        target_type="user",
        target_id=user_id,
        before=before,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
