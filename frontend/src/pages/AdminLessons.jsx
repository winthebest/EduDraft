import { useEffect, useMemo, useState } from "react";
import { api } from "../api.js";
import { formatDate } from "../utils/datetime.js";

const STATUS = {
  draft: { label: "Bản nháp", cls: "draft" },
  reviewed: { label: "Đã duyệt", cls: "approved" },
  exported: { label: "Đã xuất", cls: "exported" },
};

function fmtDate(s) {
  try {
    return formatDate(s);
  } catch {
    return "";
  }
}

export default function AdminLessons() {
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [q, setQ] = useState("");

  useEffect(() => {
    api
      .adminLessons()
      .then(setRows)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  const filtered = useMemo(() => {
    const term = q.trim().toLowerCase();
    if (!term) return rows;
    return rows.filter(
      (r) =>
        r.title.toLowerCase().includes(term) ||
        r.owner_email.toLowerCase().includes(term) ||
        (r.owner_name || "").toLowerCase().includes(term),
    );
  }, [rows, q]);


  return (
    <div className="admin-page">
      <div className="dash-section-head">
        <h2>Giáo án</h2>
        <div className="dash-tools">
          <label className="dash-search">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="11" cy="11" r="8" /><path d="m21 21-4.3-4.3" /></svg>
            <input
              type="search"
              placeholder="Tìm theo tên giáo án hoặc chủ sở hữu..."
              value={q}
              onChange={(e) => setQ(e.target.value)}
              aria-label="Tìm giáo án"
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
                <th>Giáo án</th>
                <th>Chủ sở hữu</th>
                <th className="num">Lớp</th>
                <th>Chủ đề</th>
                <th>Trạng thái</th>
                <th className="num">Học liệu</th>
                <th>Cập nhật</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((r) => {
                const st = STATUS[r.status] || STATUS.draft;
                return (
                  <tr key={r.id}>
                    <td><strong>{r.title}</strong></td>
                    <td>
                      <div className="admin-user">
                        <span>{r.owner_name || "(chưa đặt tên)"}</span>
                        <span className="muted small">{r.owner_email}</span>
                      </div>
                    </td>
                    <td className="num">{r.grade_level}</td>
                    <td className="muted small">{r.unit_topic || "Hóa học"}</td>
                    <td><span className={`badge ${st.cls}`}>{st.label}</span></td>
                    <td className="num">{r.material_count}</td>
                    <td className="muted small">{fmtDate(r.updated_at)}</td>
                  </tr>
                );
              })}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={7} className="muted" style={{ textAlign: "center", padding: "24px" }}>
                    Không có giáo án nào khớp.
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
