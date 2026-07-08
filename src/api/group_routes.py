"""Tổ chuyên môn (mục Bước 3 — TIEN_DO_RTE_NHOM_DEMO.md): nhóm GV chia sẻ giáo án nội bộ.

Quy tắc quyền đã chốt: mọi thành viên (kể cả gv_moi) được chia sẻ bài của MÌNH vào tổ
(xin góp ý); quyền quản trị (đổi role/xóa TV/đổi mã mời) + duyệt/ghim CHỈ tổ trưởng.
Chia sẻ kiểu live-view (không snapshot) — muốn sửa thì Nhân bản (POST /projects/{id}/duplicate).
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy.orm import Session

from src.api.deps import DbDep, UserDep
from src.models.db_models import Group, GroupLesson, GroupMember, LessonProject, User
from src.models.schemas import (
    GroupCreate,
    GroupDetailOut,
    GroupJoin,
    GroupLessonRow,
    GroupLessonShare,
    GroupMemberRow,
    GroupMessageCreate,
    GroupMessageRow,
    GroupOut,
    MemberRoleUpdate,
)
from src.storage import repositories

router = APIRouter(prefix="/groups", tags=["groups"])


def _member_or_404(db: Session, group_id: int, user: User) -> tuple[Group, GroupMember]:
    """Tổ + tư cách thành viên CHÍNH THỨC của user.

    Không phải thành viên -> 404 (không lộ tồn tại tổ). Người mới nhập mã đang CHỜ duyệt
    (pending) cũng bị 404: chưa được vào nội dung tổ cho tới khi tổ trưởng duyệt.
    """
    group = repositories.get_group(db, group_id)
    member = repositories.get_member(db, group_id, user.id) if group else None
    if group is None or member is None or member.status != "active":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy tổ chuyên môn")
    return group, member


def _require_to_truong(member: GroupMember) -> None:
    if member.role != "to_truong":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ tổ trưởng mới thực hiện được thao tác này.",
        )


def _group_out(group: Group, my_role: str, stats: dict, my_status: str = "active") -> GroupOut:
    return GroupOut(
        id=group.id,
        name=group.name,
        description=group.description,
        subject=group.subject,
        my_role=my_role,
        my_status=my_status,
        member_count=stats.get("members", 0),
        pending_count=stats.get("pending", 0),
        lesson_count=stats.get("lessons", 0),
        created_at=group.created_at,
    )


@router.post("", response_model=GroupOut, status_code=status.HTTP_201_CREATED)
async def create_group(payload: GroupCreate, db: DbDep, user: UserDep) -> GroupOut:
    """Tạo tổ mới — người tạo tự động là tổ trưởng."""
    group = repositories.create_group(
        db,
        name=payload.name,
        description=payload.description.strip(),
        subject=payload.subject.strip() or "chemistry",
        created_by=user.id,
    )
    return _group_out(group, "to_truong", {"members": 1, "lessons": 0})


@router.get("", response_model=list[GroupOut])
async def list_my_groups(db: DbDep, user: UserDep) -> list[GroupOut]:
    """Danh sách tổ user tham gia (kèm số thành viên/chờ duyệt/bài)."""
    rows = repositories.list_groups_for_user(db, user.id)
    stats = repositories.group_stats(db, [g.id for g, _, _ in rows])
    return [_group_out(g, role, stats.get(g.id, {}), my_status=st) for g, role, st in rows]


@router.post("/join", response_model=GroupOut)
async def join_group(payload: GroupJoin, db: DbDep, user: UserDep) -> GroupOut:
    """Gửi yêu cầu vào tổ bằng mã mời — TỔ TRƯỞNG PHẢI DUYỆT mới vào được. Sai mã -> 404.

    Nhập mã đúng chỉ tạo tư cách 'pending' (chờ duyệt); tổ trưởng duyệt ở tab Thành viên
    thì mới thành 'active' và xem được nội dung tổ. Đã là thành viên/đã gửi yêu cầu ->
    trả về trạng thái hiện tại (idempotent, không tạo trùng).
    """
    group = repositories.get_group_by_invite_code(db, payload.invite_code)
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mã mời không đúng.")
    member = repositories.get_member(db, group.id, user.id)
    if member is None:
        member = repositories.add_member(db, group.id, user.id, role="gv_moi", status="pending")
    stats = repositories.group_stats(db, [group.id]).get(group.id, {})
    return _group_out(group, member.role, stats, my_status=member.status)


@router.get("/{group_id}", response_model=GroupDetailOut)
async def group_detail(group_id: int, db: DbDep, user: UserDep) -> GroupDetailOut:
    """Chi tiết 1 tổ: thành viên, yêu cầu chờ duyệt (chỉ tổ trưởng thấy), bài đã chia sẻ."""
    group, member = _member_or_404(db, group_id, user)
    members = repositories.list_members(db, group_id)
    role_by_user = {u.id: m.role for m, u in members}
    # Yêu cầu chờ duyệt chỉ hiện cho tổ trưởng (người có quyền duyệt/từ chối).
    pending = repositories.list_pending_members(db, group_id) if member.role == "to_truong" else []
    lessons = [
        GroupLessonRow(
            project_id=p.id,
            title=p.title,
            grade_level=p.grade_level,
            lesson_type=p.lesson_type,
            shared_by=u.id,
            shared_by_name=u.display_name or u.email,
            shared_by_role=role_by_user.get(u.id, ""),
            note=gl.note,
            status=gl.status,
            pinned=gl.pinned,
            created_at=gl.created_at,
        )
        for gl, p, u in repositories.list_group_lessons(db, group_id)
    ]
    return GroupDetailOut(
        id=group.id,
        name=group.name,
        description=group.description,
        subject=group.subject,
        invite_code=group.invite_code,
        my_role=member.role,
        created_at=group.created_at,
        members=[
            GroupMemberRow(
                user_id=u.id,
                email=u.email,
                display_name=u.display_name,
                role=m.role,
                joined_at=m.joined_at,
            )
            for m, u in members
        ],
        pending_members=[
            GroupMemberRow(
                user_id=u.id,
                email=u.email,
                display_name=u.display_name,
                role=m.role,
                joined_at=m.joined_at,
            )
            for m, u in pending
        ],
        lessons=lessons,
    )


@router.post("/{group_id}/regenerate-code", response_model=GroupDetailOut)
async def regenerate_code(group_id: int, db: DbDep, user: UserDep) -> GroupDetailOut:
    """Đổi mã mời (tổ trưởng) — mã cũ hết hiệu lực ngay."""
    group, member = _member_or_404(db, group_id, user)
    _require_to_truong(member)
    repositories.regenerate_invite_code(db, group)
    return await group_detail(group_id, db, user)


@router.patch("/{group_id}/members/{uid}", response_model=GroupMemberRow)
async def update_member_role(
    group_id: int, uid: int, payload: MemberRoleUpdate, db: DbDep, user: UserDep
) -> GroupMemberRow:
    """Đổi vai trò thành viên (tổ trưởng). Không tự hạ mình nếu là tổ trưởng duy nhất."""
    _, me = _member_or_404(db, group_id, user)
    _require_to_truong(me)
    target = repositories.get_member(db, group_id, uid)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy thành viên")
    if target.user_id == user.id and payload.role != "to_truong" and repositories.count_to_truong(db, group_id) <= 1:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tổ cần ít nhất 1 tổ trưởng — hãy bổ nhiệm tổ trưởng khác trước.",
        )
    repositories.update_member_role(db, target, payload.role)
    target_user = db.get(User, uid)
    return GroupMemberRow(
        user_id=uid,
        email=target_user.email if target_user else "",
        display_name=target_user.display_name if target_user else "",
        role=target.role,
        joined_at=target.joined_at,
    )


@router.post("/{group_id}/members/{uid}/approve", response_model=GroupMemberRow)
async def approve_member(group_id: int, uid: int, db: DbDep, user: UserDep) -> GroupMemberRow:
    """Tổ trưởng DUYỆT một yêu cầu tham gia (pending -> active). Không có yêu cầu -> 404.

    Từ chối yêu cầu = xóa thành viên pending qua DELETE /members/{uid} (dùng chung).
    """
    _, me = _member_or_404(db, group_id, user)
    _require_to_truong(me)
    target = repositories.get_member(db, group_id, uid)
    if target is None or target.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không có yêu cầu tham gia nào đang chờ duyệt.",
        )
    repositories.approve_member(db, target)
    target_user = db.get(User, uid)
    return GroupMemberRow(
        user_id=uid,
        email=target_user.email if target_user else "",
        display_name=target_user.display_name if target_user else "",
        role=target.role,
        joined_at=target.joined_at,
    )


@router.delete("/{group_id}/members/{uid}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(group_id: int, uid: int, db: DbDep, user: UserDep) -> Response:
    """Xóa/từ chối thành viên (tổ trưởng) hoặc TỰ rời tổ / hủy yêu cầu chờ duyệt (uid = mình).

    Tổ trưởng duy nhất không được rời/xóa mình — bổ nhiệm người khác trước. Người đang chờ
    duyệt (pending) tự hủy yêu cầu được (uid = mình) dù chưa là thành viên chính thức.
    """
    group = repositories.get_group(db, group_id)
    me = repositories.get_member(db, group_id, user.id) if group else None
    # Rời/hủy của chính mình: chỉ cần có dòng thành viên (active HOẶC pending).
    # Xóa/từ chối người khác: phải là tổ trưởng chính thức (active).
    if group is None or me is None or (uid != user.id and me.status != "active"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy tổ chuyên môn")
    if uid != user.id:
        _require_to_truong(me)
    target = repositories.get_member(db, group_id, uid)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy thành viên")
    if target.role == "to_truong" and repositories.count_to_truong(db, group_id) <= 1:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tổ cần ít nhất 1 tổ trưởng — hãy bổ nhiệm tổ trưởng khác trước.",
        )
    repositories.remove_member(db, target)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --------------------------------------------------------------------------- #
# Giáo án trong tổ
# --------------------------------------------------------------------------- #


@router.post(
    "/{group_id}/lessons",
    response_model=GroupLessonRow,
    status_code=status.HTTP_201_CREATED,
)
async def share_lesson(group_id: int, payload: GroupLessonShare, db: DbDep, user: UserDep) -> GroupLessonRow:
    """Chia sẻ giáo án của MÌNH vào tổ (mọi thành viên — gv_moi cũng được, để xin góp ý)."""
    _, member = _member_or_404(db, group_id, user)
    project = repositories.get_project(db, payload.project_id, user.id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy giáo án (chỉ chia sẻ được bài của chính bạn).",
        )
    if repositories.get_group_lesson(db, group_id, project.id) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Giáo án này đã được chia sẻ vào tổ.",
        )
    gl = repositories.share_lesson_to_group(
        db,
        group_id=group_id,
        project_id=project.id,
        shared_by=user.id,
        note=payload.note.strip(),
    )
    return GroupLessonRow(
        project_id=project.id,
        title=project.title,
        grade_level=project.grade_level,
        lesson_type=project.lesson_type,
        shared_by=user.id,
        shared_by_name=user.display_name or user.email,
        shared_by_role=member.role,
        note=gl.note,
        status=gl.status,
        pinned=gl.pinned,
        created_at=gl.created_at,
    )


def _group_lesson_or_404(db: Session, group_id: int, project_id: int) -> GroupLesson:
    row = repositories.get_group_lesson(db, group_id, project_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Giáo án này không có trong tổ.",
        )
    return row


@router.delete("/{group_id}/lessons/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def unshare_lesson(group_id: int, project_id: int, db: DbDep, user: UserDep) -> Response:
    """Gỡ bài khỏi tổ — người đã chia sẻ hoặc tổ trưởng."""
    _, member = _member_or_404(db, group_id, user)
    row = _group_lesson_or_404(db, group_id, project_id)
    if row.shared_by != user.id and member.role != "to_truong":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ người chia sẻ hoặc tổ trưởng mới gỡ được bài.",
        )
    repositories.remove_group_lesson(db, row)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{group_id}/lessons/{project_id}/approve", response_model=GroupLessonRow)
async def toggle_approve(group_id: int, project_id: int, db: DbDep, user: UserDep) -> GroupLessonRow:
    """Duyệt / bỏ duyệt bài (tổ trưởng, toggle shared <-> approved)."""
    return _toggle_lesson(db, group_id, project_id, user, field="status")


@router.post("/{group_id}/lessons/{project_id}/pin", response_model=GroupLessonRow)
async def toggle_pin(group_id: int, project_id: int, db: DbDep, user: UserDep) -> GroupLessonRow:
    """Ghim / bỏ ghim bài lên đầu danh sách (tổ trưởng, toggle)."""
    return _toggle_lesson(db, group_id, project_id, user, field="pinned")


def _toggle_lesson(db: Session, group_id: int, project_id: int, user: User, *, field: str) -> GroupLessonRow:
    _, member = _member_or_404(db, group_id, user)
    _require_to_truong(member)
    row = _group_lesson_or_404(db, group_id, project_id)
    if field == "status":
        row.status = "approved" if row.status != "approved" else "shared"
    else:
        row.pinned = not row.pinned
    db.commit()
    db.refresh(row)
    project = db.get(LessonProject, project_id)
    sharer = db.get(User, row.shared_by)
    sharer_member = repositories.get_member(db, group_id, row.shared_by)
    return GroupLessonRow(
        project_id=project_id,
        title=project.title if project else "",
        grade_level=project.grade_level if project else 10,
        lesson_type=project.lesson_type if project else "",
        shared_by=row.shared_by,
        shared_by_name=(sharer.display_name or sharer.email) if sharer else "",
        shared_by_role=sharer_member.role if sharer_member else "",
        note=row.note,
        status=row.status,
        pinned=row.pinned,
        created_at=row.created_at,
    )


# --------------------------------------------------------------------------- #
# Thảo luận tổ + bình luận dưới giáo án (polling 12-15s, không realtime)
# --------------------------------------------------------------------------- #


@router.get("/{group_id}/messages", response_model=list[GroupMessageRow])
async def list_messages(
    group_id: int,
    db: DbDep,
    user: UserDep,
    after_id: int = 0,
    project_id: int | None = None,
) -> list[GroupMessageRow]:
    """Tin nhắn kênh chung (không project_id) / bình luận 1 bài. after_id -> chỉ tin mới hơn."""
    _member_or_404(db, group_id, user)
    if project_id is not None:
        _group_lesson_or_404(db, group_id, project_id)
    rows = repositories.list_group_messages(db, group_id, after_id=after_id, project_id=project_id)
    return [
        GroupMessageRow(
            id=m.id,
            user_id=m.user_id,
            display_name=u.display_name or u.email,
            content=m.content,
            project_id=m.project_id,
            created_at=m.created_at,
        )
        for m, u in rows
    ]


@router.post(
    "/{group_id}/messages",
    response_model=GroupMessageRow,
    status_code=status.HTTP_201_CREATED,
)
async def post_message(group_id: int, payload: GroupMessageCreate, db: DbDep, user: UserDep) -> GroupMessageRow:
    """Đăng tin nhắn tổ hoặc bình luận dưới 1 bài đã chia sẻ (nếu có project_id)."""
    _member_or_404(db, group_id, user)
    if payload.project_id is not None:
        _group_lesson_or_404(db, group_id, payload.project_id)
    msg = repositories.post_group_message(
        db,
        group_id=group_id,
        user_id=user.id,
        content=payload.content,
        project_id=payload.project_id,
    )
    return GroupMessageRow(
        id=msg.id,
        user_id=user.id,
        display_name=user.display_name or user.email,
        content=msg.content,
        project_id=msg.project_id,
        created_at=msg.created_at,
    )
