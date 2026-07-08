import { useEffect, useMemo, useState } from "react";
import { api } from "../api.js";
import { formatDate } from "../utils/datetime.js";

const DOC_STATUS = {
  uploaded: { label: "Đã tải lên", cls: "draft" },
  embedded: { label: "Đã nạp kho", cls: "approved" },
  failed: { label: "Lỗi nạp", cls: "exported" },
};

function fmtSize(b) {
  if (!b) return "0 B";
  if (b < 1024) return `${b} B`;
  if (b < 1024 * 1024) return `${(b / 1024).toFixed(1)} KB`;
  return `${(b / 1024 / 1024).toFixed(1)} MB`;
}

function ext(name) {
  const m = /\.([a-z0-9]+)$/i.exec(name || "");
  return m ? m[1].toUpperCase() : "—";
}

function fmtDate(s) {
  try {
    return formatDate(s);
  } catch {
    return "";
  }
}

export default function AdminResources() {
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [q, setQ] = useState("");

  useEffect(() => {
    api
      .adminResources()
      .then(setRows)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  const filtered = useMemo(() => {
    const term = q.trim().toLowerCase();
    if (!term) return rows;
    return rows.filter(
      (r) =>
        r.filename.toLowerCase().includes(term) ||
        r.owner_email.toLowerCase().includes(term),
    );
  }, [rows, q]);


  return (
    <div className="admin-page">
      <div className="dash-section-head">
        <h2>Học liệu</h2>
        <div className="dash-tools">
          <label className="dash-search">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="11" cy="11" r="8" /><path d="m21 21-4.3-4.3" /></svg>
            <input
              type="search"
              placeholder="Tìm theo tên file hoặc chủ sở hữu..."
              value={q}
              onChange={(e) => setQ(e.target.value)}
              aria-label="Tìm học liệu"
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
                <th>Tên file</th>
                <th>Chủ sở hữu</th>
                <th>Giáo án</th>
                <th>Loại</th>
                <th className="num">Dung lượng</th>
                <th>Trạng thái</th>
                <th>Tạo lúc</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((r) => {
                const st = DOC_STATUS[r.status] || DOC_STATUS.uploaded;
                return (
                  <tr key={r.id}>
                    <td><strong>{r.filename}</strong></td>
                    <td className="small">{r.owner_email || "—"}</td>
                    <td className="muted small">{r.project_title || `#${r.project_id}`}</td>
                    <td className="muted small">{ext(r.filename)}</td>
                    <td className="num">{fmtSize(r.size_bytes)}</td>
                    <td><span className={`badge ${st.cls}`}>{st.label}</span></td>
                    <td className="muted small">{fmtDate(r.created_at)}</td>
                  </tr>
                );
              })}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={7} className="muted" style={{ textAlign: "center", padding: "24px" }}>
                    Chưa có học liệu nào.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
