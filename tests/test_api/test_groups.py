"""Test Tổ chuyên môn: tạo/join bằng mã, quyền theo role, chia sẻ + đọc bài theo tổ,
nhân bản, tin nhắn polling (after_id), xóa user thành viên không vướng FK."""
import pytest

from src.storage import repositories
from src.storage.database import SessionLocal

_PW = "matkhau-test-123"


async def _login_as(client, email: str):
    """Đăng nhập user (tạo mới nếu chưa có) — cookie phiên ghi đè lên phiên trước."""
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": _PW})
    if res.status_code != 200:
        res = await client.post(
            "/api/v1/auth/register", json={"email": email, "password": _PW}
        )
        assert res.status_code == 201, res.text
    return res.json()["user"]


async def _create_project(client, title="Bài học nguyên tử và bảng tuần hoàn"):
    res = await client.post("/api/v1/projects", json={"title": title})
    assert res.status_code == 201, res.text
    return res.json()


@pytest.fixture
async def group_with_two_members(client):
    """Tổ do totruong@ tạo + gvmoi@ join bằng mã VÀ ĐÃ ĐƯỢC TỔ TRƯỞNG DUYỆT.

    Trả (group_id, invite_code). Sau khi có duyệt tham gia, join chỉ tạo tư cách pending;
    fixture này duyệt luôn để các test phía sau có 2 thành viên chính thức như trước.
    """
    await _login_as(client, "totruong@test.local")
    res = await client.post("/api/v1/groups", json={"name": "Tổ Hóa 10"})
    assert res.status_code == 201, res.text
    group = res.json()
    assert group["my_role"] == "to_truong"

    detail = await client.get(f"/api/v1/groups/{group['id']}")
    code = detail.json()["invite_code"]

    gvmoi = await _login_as(client, "gvmoi@test.local")
    res = await client.post("/api/v1/groups/join", json={"invite_code": code})
    assert res.status_code == 200, res.text
    assert res.json()["my_status"] == "pending"  # chưa vào được, chờ tổ trưởng duyệt

    # Tổ trưởng duyệt -> gvmoi thành thành viên chính thức.
    await _login_as(client, "totruong@test.local")
    res = await client.post(
        f"/api/v1/groups/{group['id']}/members/{gvmoi['id']}/approve"
    )
    assert res.status_code == 200, res.text
    return group["id"], code


async def test_join_requires_leader_approval(client):
    """Nhập mã đúng chỉ tạo yêu cầu pending; chỉ tổ trưởng duyệt mới vào được nội dung tổ."""
    leader = await _login_as(client, "leader-approve@test.local")
    gid = (await client.post("/api/v1/groups", json={"name": "Tổ cần duyệt"})).json()["id"]
    code = (await client.get(f"/api/v1/groups/{gid}")).json()["invite_code"]

    # Người xin vào: join -> pending, CHƯA phải thành viên (xem chi tiết tổ -> 404).
    applicant = await _login_as(client, "xin-vao@test.local")
    res = await client.post("/api/v1/groups/join", json={"invite_code": code})
    assert res.status_code == 200 and res.json()["my_status"] == "pending"
    assert (await client.get(f"/api/v1/groups/{gid}")).status_code == 404
    # Tổ hiện trong danh sách của tôi nhưng mang trạng thái pending.
    mine = (await client.get("/api/v1/groups")).json()
    assert mine[0]["my_status"] == "pending"

    # Thành viên thường chưa thấy yêu cầu; tổ trưởng thì thấy trong pending_members.
    await _login_as(client, "leader-approve@test.local")
    detail = (await client.get(f"/api/v1/groups/{gid}")).json()
    assert len(detail["members"]) == 1  # mới chỉ có tổ trưởng
    assert [m["email"] for m in detail["pending_members"]] == ["xin-vao@test.local"]
    groups = (await client.get("/api/v1/groups")).json()
    assert groups[0]["pending_count"] == 1

    # Người chưa được duyệt không được duyệt hộ (không phải thành viên) -> 404.
    await _login_as(client, "xin-vao@test.local")
    assert (
        await client.post(f"/api/v1/groups/{gid}/members/{applicant['id']}/approve")
    ).status_code == 404

    # Tổ trưởng duyệt -> pending thành active; giờ applicant vào được nội dung tổ.
    await _login_as(client, "leader-approve@test.local")
    res = await client.post(f"/api/v1/groups/{gid}/members/{applicant['id']}/approve")
    assert res.status_code == 200
    # Duyệt lại yêu cầu đã hết pending -> 404.
    assert (
        await client.post(f"/api/v1/groups/{gid}/members/{applicant['id']}/approve")
    ).status_code == 404

    await _login_as(client, "xin-vao@test.local")
    detail = (await client.get(f"/api/v1/groups/{gid}")).json()
    assert detail["my_role"] == "gv_moi"
    assert {m["email"] for m in detail["members"]} == {
        "leader-approve@test.local",
        "xin-vao@test.local",
    }
    assert detail["pending_members"] == []  # thành viên thường không nhận danh sách chờ


async def test_pending_applicant_can_cancel_request(client):
    """Người đang chờ duyệt tự hủy yêu cầu (rời) được dù chưa là thành viên chính thức."""
    await _login_as(client, "leader-cancel@test.local")
    gid = (await client.post("/api/v1/groups", json={"name": "Tổ hủy yêu cầu"})).json()["id"]
    code = (await client.get(f"/api/v1/groups/{gid}")).json()["invite_code"]

    applicant = await _login_as(client, "xin-roi@test.local")
    await client.post("/api/v1/groups/join", json={"invite_code": code})
    res = await client.delete(f"/api/v1/groups/{gid}/members/{applicant['id']}")
    assert res.status_code == 204
    assert (await client.get("/api/v1/groups")).json() == []  # không còn tổ nào

    # Tổ trưởng không còn yêu cầu nào chờ duyệt.
    await _login_as(client, "leader-cancel@test.local")
    detail = (await client.get(f"/api/v1/groups/{gid}")).json()
    assert detail["pending_members"] == []


async def test_create_and_join_by_code(client, group_with_two_members):
    gid, code = group_with_two_members

    # Sai mã -> 404; join lại mã đúng khi ĐÃ là thành viên -> idempotent (giữ active).
    res = await client.post("/api/v1/groups/join", json={"invite_code": "SAIMA123"})
    assert res.status_code == 404
    res = await client.post("/api/v1/groups/join", json={"invite_code": code})
    assert res.status_code == 200
    assert res.json()["my_status"] == "active"  # đã được duyệt -> không rớt về pending

    detail = (await client.get(f"/api/v1/groups/{gid}")).json()
    assert len(detail["members"]) == 2
    roles = {m["email"]: m["role"] for m in detail["members"]}
    assert roles["totruong@test.local"] == "to_truong"
    assert roles["gvmoi@test.local"] == "gv_moi"

    # Danh sách tổ của tôi có số liệu.
    groups = (await client.get("/api/v1/groups")).json()
    assert groups[0]["member_count"] == 2


async def test_outsider_blocked_and_only_leader_admin(client, group_with_two_members):
    gid, _ = group_with_two_members

    # Người ngoài tổ: xem chi tiết/tin nhắn -> 404 (không lộ tồn tại tổ).
    await _login_as(client, "nguoingoai@test.local")
    assert (await client.get(f"/api/v1/groups/{gid}")).status_code == 404
    assert (await client.get(f"/api/v1/groups/{gid}/messages")).status_code == 404

    # gv_moi: không đổi mã mời, không đổi role, không duyệt bài -> 403.
    await _login_as(client, "gvmoi@test.local")
    assert (await client.post(f"/api/v1/groups/{gid}/regenerate-code")).status_code == 403
    detail = (await client.get(f"/api/v1/groups/{gid}")).json()
    leader_id = next(
        m["user_id"] for m in detail["members"] if m["role"] == "to_truong"
    )
    res = await client.patch(
        f"/api/v1/groups/{gid}/members/{leader_id}", json={"role": "gv_moi"}
    )
    assert res.status_code == 403

    # Tổ trưởng đổi role + đổi mã mời được; nhưng không tự hạ mình khi là tổ trưởng duy nhất.
    await _login_as(client, "totruong@test.local")
    me = (await client.get("/api/v1/auth/me")).json()
    gvmoi_id = next(
        m["user_id"] for m in detail["members"] if m["email"] == "gvmoi@test.local"
    )
    res = await client.patch(
        f"/api/v1/groups/{gid}/members/{gvmoi_id}", json={"role": "gv_lau_nam"}
    )
    assert res.status_code == 200 and res.json()["role"] == "gv_lau_nam"
    res = await client.patch(
        f"/api/v1/groups/{gid}/members/{me['id']}", json={"role": "gv_moi"}
    )
    assert res.status_code == 409  # tổ trưởng duy nhất
    old_code = detail["invite_code"]
    res = await client.post(f"/api/v1/groups/{gid}/regenerate-code")
    assert res.status_code == 200 and res.json()["invite_code"] != old_code


async def test_share_lesson_and_group_read_access(client, group_with_two_members):
    gid, _ = group_with_two_members

    # gv_moi VẪN chia sẻ được bài của mình (xin góp ý) — quyết định đã chốt.
    await _login_as(client, "gvmoi@test.local")
    project = await _create_project(client, "Bài của GV mới cần góp ý nhé")
    res = await client.post(
        f"/api/v1/groups/{gid}/lessons",
        json={"project_id": project["id"], "note": "Nhờ tổ góp ý phần khởi động"},
    )
    assert res.status_code == 201, res.text
    # Chia sẻ trùng -> 409; chia sẻ bài người khác -> 404.
    res = await client.post(
        f"/api/v1/groups/{gid}/lessons", json={"project_id": project["id"]}
    )
    assert res.status_code == 409

    # Thành viên khác ĐỌC được bài qua tổ (viewer), nhưng không sửa được.
    await _login_as(client, "totruong@test.local")
    res = await client.get(f"/api/v1/projects/{project['id']}")
    assert res.status_code == 200
    assert res.json()["access"] == "viewer"
    res = await client.put(
        f"/api/v1/projects/{project['id']}", json={"title": "Đổi tên bài người khác"}
    )
    assert res.status_code == 404  # endpoint ghi vẫn get_owned

    # Duyệt + ghim (tổ trưởng, toggle).
    res = await client.post(f"/api/v1/groups/{gid}/lessons/{project['id']}/approve")
    assert res.status_code == 200 and res.json()["status"] == "approved"
    res = await client.post(f"/api/v1/groups/{gid}/lessons/{project['id']}/pin")
    assert res.status_code == 200 and res.json()["pinned"] is True

    # gv_moi không duyệt được bài.
    await _login_as(client, "gvmoi@test.local")
    res = await client.post(f"/api/v1/groups/{gid}/lessons/{project['id']}/approve")
    assert res.status_code == 403

    # Người ngoài tổ vẫn không đọc được bài.
    await _login_as(client, "nguoingoai@test.local")
    assert (await client.get(f"/api/v1/projects/{project['id']}")).status_code == 404

    # Gỡ bài: người chia sẻ tự gỡ được.
    await _login_as(client, "gvmoi@test.local")
    res = await client.delete(f"/api/v1/groups/{gid}/lessons/{project['id']}")
    assert res.status_code == 204
    await _login_as(client, "totruong@test.local")
    assert (await client.get(f"/api/v1/projects/{project['id']}")).status_code == 404


async def test_duplicate_project(client, group_with_two_members):
    gid, _ = group_with_two_members

    # Bài của mình: nhân bản kèm draft (seed draft như trạng thái sau khi sinh).
    await _login_as(client, "totruong@test.local")
    mine = await _create_project(client, "Bài của tổ trưởng về liên kết hóa học")
    with SessionLocal() as db:
        repositories.upsert_draft(
            db, mine["id"], {"lesson_overview": "Tổng quan bản gốc"}, [], []
        )
    res = await client.post(f"/api/v1/projects/{mine['id']}/duplicate")
    assert res.status_code == 201, res.text
    clone = res.json()
    assert clone["title"].endswith("(Bản sao)")
    assert clone["status"] == "draft" and clone["access"] == "owner"
    draft = (await client.get(f"/api/v1/projects/{clone['id']}/draft")).json()
    assert draft["draft"]["lesson_overview"] == "Tổng quan bản gốc"

    # Bài trong tổ (của người khác): nhân bản được, bản sao thuộc về MÌNH.
    res = await client.post(
        f"/api/v1/groups/{gid}/lessons", json={"project_id": mine["id"]}
    )
    assert res.status_code == 201
    await _login_as(client, "gvmoi@test.local")
    res = await client.post(f"/api/v1/projects/{mine['id']}/duplicate")
    assert res.status_code == 201, res.text
    my_clone = res.json()
    assert my_clone["owner_id"] != mine["owner_id"]
    res = await client.put(
        f"/api/v1/projects/{my_clone['id']}", json={"unit_topic": "Sửa bản sao"}
    )
    assert res.status_code == 200  # bản sao sửa thoải mái

    # Bài lạ (không quyền đọc) -> 404.
    await _login_as(client, "nguoingoai@test.local")
    assert (await client.post(f"/api/v1/projects/{mine['id']}/duplicate")).status_code == 404


async def test_messages_polling_and_comments(client, group_with_two_members):
    gid, _ = group_with_two_members

    await _login_as(client, "totruong@test.local")
    res = await client.post(
        f"/api/v1/groups/{gid}/messages", json={"content": "Chào cả tổ"}
    )
    assert res.status_code == 201, res.text
    first_id = res.json()["id"]

    await _login_as(client, "gvmoi@test.local")
    await client.post(f"/api/v1/groups/{gid}/messages", json={"content": "Em chào thầy"})

    # Polling after_id: chỉ nhận tin MỚI HƠN.
    msgs = (await client.get(f"/api/v1/groups/{gid}/messages")).json()
    assert [m["content"] for m in msgs] == ["Chào cả tổ", "Em chào thầy"]
    newer = (
        await client.get(f"/api/v1/groups/{gid}/messages", params={"after_id": first_id})
    ).json()
    assert [m["content"] for m in newer] == ["Em chào thầy"]

    # Bình luận dưới giáo án tách khỏi kênh chung (lọc theo project_id).
    project = await _create_project(client, "Bài để nhận bình luận trong tổ")
    await client.post(f"/api/v1/groups/{gid}/lessons", json={"project_id": project["id"]})
    res = await client.post(
        f"/api/v1/groups/{gid}/messages",
        json={"content": "Phần khởi động nên thêm thí nghiệm", "project_id": project["id"]},
    )
    assert res.status_code == 201
    comments = (
        await client.get(
            f"/api/v1/groups/{gid}/messages", params={"project_id": project["id"]}
        )
    ).json()
    assert len(comments) == 1
    general = (await client.get(f"/api/v1/groups/{gid}/messages")).json()
    assert all(m["project_id"] is None for m in general)

    # Bình luận vào bài KHÔNG có trong tổ -> 404; nội dung quá 2000 ký tự -> 422.
    other = await _create_project(client, "Bài chưa chia sẻ vào tổ nào cả")
    res = await client.post(
        f"/api/v1/groups/{gid}/messages",
        json={"content": "?", "project_id": other["id"]},
    )
    assert res.status_code == 404
    res = await client.post(
        f"/api/v1/groups/{gid}/messages", json={"content": "x" * 2001}
    )
    assert res.status_code == 422


async def test_delete_member_user_no_fk_error(client, group_with_two_members):
    """Xóa user là thành viên tổ (có bài chia sẻ + tin nhắn) không vướng FK."""
    gid, _ = group_with_two_members

    await _login_as(client, "gvmoi@test.local")
    project = await _create_project(client, "Bài sẽ biến mất khi xóa user")
    await client.post(f"/api/v1/groups/{gid}/lessons", json={"project_id": project["id"]})
    await client.post(f"/api/v1/groups/{gid}/messages", json={"content": "Tin sẽ bị dọn"})

    with SessionLocal() as db:
        user = repositories.get_user_by_email(db, "gvmoi@test.local")
        repositories.delete_user(db, user)  # không raise = FK sạch
        assert repositories.get_user_by_email(db, "gvmoi@test.local") is None

    # Tổ vẫn hoạt động; bài + tin nhắn của user đã bị dọn khỏi tổ.
    await _login_as(client, "totruong@test.local")
    detail = (await client.get(f"/api/v1/groups/{gid}")).json()
    assert [m["email"] for m in detail["members"]] == ["totruong@test.local"]
    assert detail["lessons"] == []


async def test_delete_group_creator_transfers_or_removes(client):
    """Xóa user TẠO tổ: còn thành viên -> chuyển created_by; tổ 1 mình -> xóa cả tổ."""
    creator = await _login_as(client, "chutosap-xoa@test.local")
    res = await client.post("/api/v1/groups", json={"name": "Tổ sắp mồ côi"})
    gid = res.json()["id"]
    code = (await client.get(f"/api/v1/groups/{gid}")).json()["invite_code"]

    await _login_as(client, "nguoikethua@test.local")
    await client.post("/api/v1/groups/join", json={"invite_code": code})

    with SessionLocal() as db:
        user = repositories.get_user_by_id(db, creator["id"])
        repositories.delete_user(db, user)
        group = repositories.get_group(db, gid)
        assert group is not None  # tổ còn thành viên -> giữ, đổi chủ

    # Tổ 1 mình -> xóa user thì tổ biến mất luôn.
    solo = await _login_as(client, "motminhmotto@test.local")
    res = await client.post("/api/v1/groups", json={"name": "Tổ một người"})
    solo_gid = res.json()["id"]
    with SessionLocal() as db:
        user = repositories.get_user_by_id(db, solo["id"])
        repositories.delete_user(db, user)
        assert repositories.get_group(db, solo_gid) is None
