import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { useAuth, canAdminWrite, ROLE_META } from "../auth.jsx";
import ActionMenu from "../components/ActionMenu.jsx";
import ConfirmDialog from "../components/ConfirmDialog.jsx";
import QuotaBadge from "../components/QuotaBadge.jsx";

const nf = new Intl.NumberFormat("vi-VN");
const usd = (n) => `$${(n ?? 0).toFixed(4)}`;

function fmtDate(s) {
  try {
    return new Date(s).toLocaleDateString("vi-VN");
  } catch {
    return "";
  }
}

export default function AdminUsers() {
  const { user } = useAuth();
  const canManage = canAdminWrite(user); // admin phụ chỉ xem -> ẩn mọi thao tác
  const navigate = useNavigate();
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [q, setQ] = useState("");
  const [busyId, setBusyId] = useState(null);
  const [confirm, setConfirm] = useState(null); // user đang chờ xác nhận xóa

  async function load() {
    setLoading(true);
    try {
      setUsers(await api.listUsers());
      setError("");
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  const filtered = useMemo(() => {
    const term = q.trim().toLowerCase();
    if (!term) return users;
    return users.filter(
      (u) =>
        u.email.toLowerCase().includes(term) ||
        (u.display_name || "").toLowerCase().includes(term),
    );
  }, [users, q]);


  async function patch(u, data) {
    setBusyId(u.id);
    setError("");
    try {
      const updated = await api.updateUser(u.id, data);
      setUsers((prev) => prev.map((x) => (x.id === u.id ? updated : x)));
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
      setUsers((prev) => prev.filter((x) => x.id !== u.id));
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
        </div>
      </div>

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
              {filtered.map((u) => {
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
              {filtered.length === 0 && (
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
