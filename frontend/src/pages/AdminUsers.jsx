import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { formatDate } from "../utils/datetime.js";
import { useAuth, canAdminWrite, ROLE_META } from "../auth.jsx";
import ActionMenu from "../components/ActionMenu.jsx";
import ConfirmDialog from "../components/ConfirmDialog.jsx";
import QuotaBadge from "../components/QuotaBadge.jsx";

const nf = new Intl.NumberFormat("vi-VN");
const usd = (n) => `$${(n ?? 0).toFixed(4)}`;

function fmtDate(s) {
  try {
    return formatDate(s);
  } catch {
    return "";
  }
}

export default function AdminUsers() {
  const { user } = useAuth();
  const canManage = canAdminWrite(user); // admin phụ chỉ xem -> ẩn mọi thao tác
  const navigate = useNavigate();
  const PAGE_SIZE = 25;
  const [users, setUsers] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [q, setQ] = useState(""); // giá trị ô tìm (gõ tới đâu hiện tới đó)
  const [debouncedQ, setDebouncedQ] = useState(""); // giá trị thực gửi lên server
  const [roleFilter, setRoleFilter] = useState("all"); // all | user | admin | admin_viewer
  const [statusFilter, setStatusFilter] = useState("all"); // all | active | locked
  const [busyId, setBusyId] = useState(null);
  const [confirm, setConfirm] = useState(null); // user đang chờ xác nhận xóa

  // Gõ tìm -> chờ 300ms mới gọi API (tránh gọi mỗi ký tự) + về trang 1.
  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedQ(q.trim());
      setPage(1);
    }, 300);
    return () => clearTimeout(t);
  }, [q]);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.listUsers({
        q: debouncedQ,
        role: roleFilter === "all" ? "" : roleFilter,
        active: statusFilter === "all" ? null : statusFilter === "active",
        page,
        pageSize: PAGE_SIZE,
      });
      setUsers(res.items);
      setTotal(res.total);
      setError("");
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, [debouncedQ, roleFilter, statusFilter, page]);

  useEffect(() => {
    load();
  }, [load]);

  const hasFilter = q.trim() !== "" || roleFilter !== "all" || statusFilter !== "all";
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const rangeStart = total === 0 ? 0 : (page - 1) * PAGE_SIZE + 1;
  const rangeEnd = Math.min(page * PAGE_SIZE, total);

  function changeRole(v) {
    setRoleFilter(v);
    setPage(1);
  }
  function changeStatus(v) {
    setStatusFilter(v);
    setPage(1);
  }
  function clearFilters() {
    setQ("");
    setRoleFilter("all");
    setStatusFilter("all");
    setPage(1);
  }

  async function patch(u, data) {
    setBusyId(u.id);
    setError("");
    try {
      const updated = await api.updateUser(u.id, data);
      // Cập nhật tại chỗ cho mượt; nếu đang lọc theo role/trạng thái thì tải lại để
      // hàng không còn khớp bị loại đúng theo server.
      if (roleFilter !== "all" || statusFilter !== "all") await load();
      else setUsers((prev) => prev.map((x) => (x.id === u.id ? updated : x)));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusyId(null);
    }
  }

  async function remove(u) {
    setBusyId(u.id);
    setError("");
    try {
      await api.deleteUser(u.id);
      // Trang bây giờ hụt 1 dòng -> nếu vừa xóa dòng cuối của trang cuối, lùi 1 trang;
      // còn lại tải lại trang hiện tại để đủ số dòng & tổng chính xác.
      if (users.length === 1 && page > 1) setPage((p) => p - 1);
      else await load();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="admin-page">
      <div className="dash-section-head">
        <h2>Quản lý người dùng</h2>
        <div className="dash-tools">
          <label className="dash-search">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="11" cy="11" r="8" /><path d="m21 21-4.3-4.3" /></svg>
            <input
              type="search"
              placeholder="Tìm theo email hoặc tên..."
              value={q}
              onChange={(e) => setQ(e.target.value)}
              aria-label="Tìm người dùng"
            />
          </label>
          <div className="dash-filter">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M22 3H2l8 9.5V20l4-2v-5.5L22 3Z" /></svg>
            <select
              value={roleFilter}
              onChange={(e) => changeRole(e.target.value)}
              aria-label="Lọc theo vai trò"
            >
              <option value="all">Mọi vai trò</option>
              <option value="user">Người dùng</option>
              <option value="admin">Quản trị</option>
              <option value="admin_viewer">Quản trị (chỉ xem)</option>
            </select>
          </div>
          <div className="dash-filter">
            <select
              value={statusFilter}
              onChange={(e) => changeStatus(e.target.value)}
              aria-label="Lọc theo trạng thái"
            >
              <option value="all">Mọi trạng thái</option>
              <option value="active">Đang hoạt động</option>
              <option value="locked">Đã khóa</option>
            </select>
          </div>
          {hasFilter && (
            <button type="button" className="btn btn-ghost sm" onClick={clearFilters}>
              Xóa lọc
            </button>
          )}
        </div>
      </div>

      {!loading && (
        <p className="muted small" style={{ margin: "0 0 10px" }}>
          {total === 0
            ? "Không có người dùng nào khớp."
            : `Hiển thị ${nf.format(rangeStart)}–${nf.format(rangeEnd)} trong ${nf.format(total)} người dùng`}
        </p>
      )}

      {error && (
        <p className="banner warn-banner" role="alert">
          {error}
        </p>
      )}

      {loading ? (
        <p className="muted">Đang tải…</p>
      ) : (
        <div className="admin-table-wrap">
          <table className="admin-table">
            <thead>
              <tr>
                <th>Người dùng</th>
                <th>Vai trò</th>
                <th>Trạng thái</th>
                <th className="num">Giáo án</th>
                <th className="num">Hôm nay</th>
                <th className="num">Token</th>
                <th className="num">Cost/tháng</th>
                <th>Hạn mức</th>
                <th>Tạo lúc</th>
                <th className="actions">Hành động</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => {
                const isSelf = user && u.id === user.id;
                const busy = busyId === u.id;
                return (
                  <tr key={u.id} className={u.is_active ? "" : "locked"}>
                    <td>
                      <div className="admin-user">
                        <strong>{u.display_name || "(chưa đặt tên)"}</strong>
                        <span className="muted small">{u.email}</span>
                      </div>
                    </td>
                    <td>
                      <span className={`badge ${(ROLE_META[u.role] || ROLE_META.user).cls}`}>
                        {(ROLE_META[u.role] || ROLE_META.user).label}
                      </span>
                    </td>
                    <td>
                      <span className={`badge ${u.is_active ? "approved" : "exported"}`}>
                        {u.is_active ? "Hoạt động" : "Đã khóa"}
                      </span>
                    </td>
                    <td className="num">{u.project_count}</td>
                    <td className="num">{u.projects_today}</td>
                    <td className="num">{nf.format(u.tokens_total)}</td>
                    <td className="num">{usd(u.cost_month_usd)}</td>
                    <td><QuotaBadge state={u.quota_state} pct={u.quota_pct} /></td>
                    <td className="muted small">{fmtDate(u.created_at)}</td>
                    <td className="actions">
                      <Link className="btn btn-ghost sm" to={`/admin/users/${u.id}`}>
                        Chi tiết
                      </Link>
                      {canManage && (
                        <ActionMenu
                          items={[
                            u.role !== "admin" && {
                              label: "Cấp quyền admin",
                              disabled: busy || isSelf,
                              onClick: () => patch(u, { role: "admin" }),
                            },
                            u.role !== "admin_viewer" && {
                              label: "Cấp quyền quản trị (chỉ xem)",
                              disabled: busy || isSelf,
                              onClick: () => patch(u, { role: "admin_viewer" }),
                            },
                            u.role !== "user" && {
                              label: "Chuyển về người dùng",
                              disabled: busy || isSelf,
                              onClick: () => patch(u, { role: "user" }),
                            },
                            {
                              label: u.is_active ? "Khóa tài khoản" : "Mở khóa tài khoản",
                              disabled: busy || isSelf,
                              onClick: () => patch(u, { is_active: !u.is_active }),
                            },
                            {
                              label: "Đặt hạn mức",
                              onClick: () => navigate(`/admin/users/${u.id}?tab=quota`),
                            },
                            {
                              label: "Xóa tài khoản",
                              danger: true,
                              disabled: busy || isSelf,
                              onClick: () => setConfirm(u),
                            },
                          ].filter(Boolean)}
                        />
                      )}
                    </td>
                  </tr>
                );
              })}
              {users.length === 0 && (
                <tr>
                  <td colSpan={10} className="muted" style={{ textAlign: "center", padding: "24px" }}>
                    Không có người dùng nào khớp.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      {!loading && total > 0 && pageCount > 1 && (
        <div className="admin-pager">
          <button
            type="button"
            className="btn btn-ghost sm"
            disabled={page <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
          >
            ← Trước
          </button>
          <span className="muted small">
            Trang {nf.format(page)} / {nf.format(pageCount)}
          </span>
          <button
            type="button"
            className="btn btn-ghost sm"
            disabled={page >= pageCount}
            onClick={() => setPage((p) => Math.min(pageCount, p + 1))}
          >
            Sau →
          </button>
        </div>
      )}

      <ConfirmDialog
        open={!!confirm}
        title="Xóa tài khoản"
        message={`Xóa "${confirm?.email}" sẽ xóa luôn toàn bộ giáo án của họ. Thao tác không thể hoàn tác.`}
        requireText={confirm?.email}
        confirmLabel="Xóa vĩnh viễn"
        danger
        onCancel={() => setConfirm(null)}
        onConfirm={() => {
          remove(confirm);
          setConfirm(null);
        }}
      />
    </div>
  );
}
