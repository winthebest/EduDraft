import { useEffect, useState } from "react";
import { api } from "../api.js";
import { formatDateTime } from "../utils/datetime.js";

const nf = new Intl.NumberFormat("vi-VN");

export const ACTION_LABEL = {
  "role.grant": "Cấp quyền admin",
  "role.grant_viewer": "Cấp quyền quản trị (chỉ xem)",
  "role.revoke": "Bỏ quyền admin",
  "user.lock": "Khóa tài khoản",
  "user.unlock": "Mở khóa tài khoản",
  "user.delete": "Xóa tài khoản",
};

export function fmtTime(s) {
  try {
    return formatDateTime(s);
  } catch {
    return "";
  }
}

export default function AdminAuditLogs() {
  const [data, setData] = useState(null);
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");
  const pageSize = 30;

  useEffect(() => {
    api.adminAuditLogs(page, pageSize).then(setData).catch((e) => setError(e.message));
  }, [page]);


  const totalPages = data ? Math.max(1, Math.ceil(data.total / pageSize)) : 1;

  return (
    <div className="admin-page">
      <div className="dash-welcome" style={{ marginBottom: 18 }}>
        <h1>Nhật ký quản trị</h1>
        <p>Lịch sử thao tác quản trị (cấp quyền, khóa, xóa…).</p>
      </div>

      {error && (
        <p className="banner warn-banner" role="alert">
          {error}
        </p>
      )}

      {!data ? (
        <p className="muted">Đang tải…</p>
      ) : (
        <div className="admin-table-wrap">
          <table className="admin-table">
            <thead>
              <tr>
                <th>Thời gian</th>
                <th>Người thực hiện</th>
                <th>Hành động</th>
                <th>Đối tượng</th>
                <th>Thay đổi</th>
                <th>Kết quả</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((r) => (
                <tr key={r.id}>
                  <td className="muted small">{fmtTime(r.created_at)}</td>
                  <td className="small">{r.actor_email || "—"}</td>
                  <td><span className="badge draft">{ACTION_LABEL[r.action] || r.action}</span></td>
                  <td className="small">
                    {r.target_type === "user" ? "User" : r.target_type} #{r.target_id}
                    {r.before_data?.email && <span className="muted small"> · {r.before_data.email}</span>}
                  </td>
                  <td className="muted small">
                    {r.before_data && r.after_data && (r.after_data.role || r.after_data.is_active !== undefined)
                      ? `${JSON.stringify(r.before_data)} → ${JSON.stringify(r.after_data)}`
                      : r.before_data?.email
                        ? `xóa ${r.before_data.email}`
                        : "—"}
                  </td>
                  <td>
                    <span className={`badge ${r.success ? "approved" : "exported"}`}>
                      {r.success ? "Thành công" : "Thất bại"}
                    </span>
                  </td>
                </tr>
              ))}
              {data.items.length === 0 && (
                <tr>
                  <td colSpan={6} className="muted" style={{ textAlign: "center", padding: "24px" }}>
                    Chưa có thao tác quản trị nào được ghi.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      {data && totalPages > 1 && (
        <div className="dash-pagination" style={{ marginTop: 14 }}>
          <button type="button" className="page-btn muted" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
            ‹ Trước
          </button>
          <span className="muted small" style={{ alignSelf: "center" }}>
            Trang {page}/{totalPages} · {nf.format(data.total)} bản ghi
          </span>
          <button type="button" className="page-btn muted" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>
            Sau ›
          </button>
        </div>
      )}
    </div>
  );
}
