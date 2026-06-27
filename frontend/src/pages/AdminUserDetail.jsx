import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { api } from "../api.js";
import { useAuth, canAdminWrite, ROLE_META } from "../auth.jsx";
import { ACTION_LABEL, fmtTime } from "./AdminAuditLogs.jsx";
import QuotaBadge from "../components/QuotaBadge.jsx";

const nf = new Intl.NumberFormat("vi-VN");
const usd = (n) => `$${(n ?? 0).toFixed(4)}`;
const secs = (ms) => `${((ms ?? 0) / 1000).toFixed(1)}s`;

const STATUS = {
  draft: { label: "Bản nháp", cls: "draft" },
  reviewed: { label: "Đã duyệt", cls: "approved" },
  exported: { label: "Đã xuất", cls: "exported" },
};

const TABS = [
  ["overview", "Tổng quan"],
  ["quota", "Hạn mức"],
  ["lessons", "Giáo án"],
  ["ai", "Sử dụng AI"],
  ["history", "Lịch sử hoạt động"],
];

function Metric({ label, children }) {
  return (
    <div className="metric-card">
      <small>{label}</small>
      <strong>{children}</strong>
    </div>
  );
}

const DIMS = [
  ["cost", "Chi phí (USD/tháng)", "monthly_cost_limit", (v) => `$${Number(v).toFixed(4)}`],
  ["tokens", "Token/tháng", "monthly_token_limit", (v) => new Intl.NumberFormat("vi-VN").format(v)],
  ["lessons", "Giáo án/tháng", "monthly_lesson_limit", (v) => v],
];

// Tab hạn mức: hiển thị usage/limit + % từng chiều và form đặt hạn mức riêng cho user.
function QuotaTab({ userId, initial, canManage }) {
  const [q, setQ] = useState(initial);
  const [form, setForm] = useState(() => ({
    monthly_cost_limit: initial?.limits?.cost ?? "",
    monthly_token_limit: initial?.limits?.tokens ?? "",
    monthly_lesson_limit: initial?.limits?.lessons ?? "",
    enabled: initial?.has_override ?? true,
  }));
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");

  if (!q) return <p className="muted">Không có dữ liệu hạn mức.</p>;

  async function save() {
    setBusy(true);
    setMsg("");
    try {
      const body = {
        monthly_cost_limit: form.monthly_cost_limit === "" ? 0 : Number(form.monthly_cost_limit),
        monthly_token_limit: form.monthly_token_limit === "" ? 0 : Number(form.monthly_token_limit),
        monthly_lesson_limit: form.monthly_lesson_limit === "" ? 0 : Number(form.monthly_lesson_limit),
        enabled: form.enabled,
      };
      const updated = await api.updateUserQuota(userId, body);
      setQ(updated);
      setMsg("Đã lưu hạn mức.");
    } catch (e) {
      setMsg(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="quota-tab">
      <div className="quota-status-row">
        <QuotaBadge state={q.state} pct={q.worst_pct} />
        <span className="muted small">
          {q.has_override ? "Đang dùng hạn mức riêng" : "Đang dùng hạn mức mặc định"}
          {q.enforced ? " · đang áp dụng chặn" : " · chỉ theo dõi (chưa chặn)"}
        </span>
      </div>

      <div className="metric-grid" style={{ marginTop: 12 }}>
        {DIMS.map(([key, label, , fmt]) => {
          const used = q.usage[key];
          const limit = q.limits[key];
          const pct = q.pct[key];
          return (
            <div className="metric-card" key={key}>
              <small>{label}</small>
              <strong>
                {fmt(used)} <span className="muted">/ {limit == null ? "∞" : fmt(limit)}</span>
              </strong>
              <div className="quota-bar">
                <span
                  className={`quota-bar-fill ${pct >= 100 ? "over" : pct >= 80 ? "warn" : ""}`}
                  style={{ width: `${Math.min(100, pct)}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>

      {!canManage ? (
        <p className="muted small" style={{ marginTop: 16 }}>
          Tài khoản admin phụ chỉ xem — không thể chỉnh hạn mức.
        </p>
      ) : (
      <>
      <h2 className="admin-sub">Đặt hạn mức riêng</h2>
      <p className="muted small">Để trống hoặc 0 = không giới hạn chiều đó.</p>
      <div className="quota-form">
        {DIMS.map(([key, label, field]) => (
          <label key={field} className="quota-field">
            <span>{label}</span>
            <input
              type="number"
              min="0"
              step={key === "cost" ? "0.0001" : "1"}
              value={form[field]}
              onChange={(e) => setForm((f) => ({ ...f, [field]: e.target.value }))}
            />
          </label>
        ))}
        <label className="quota-field-check">
          <input
            type="checkbox"
            checked={form.enabled}
            onChange={(e) => setForm((f) => ({ ...f, enabled: e.target.checked }))}
          />
          <span>Kích hoạt hạn mức riêng (bỏ chọn = quay về mặc định)</span>
        </label>
      </div>
      <div className="quota-actions">
        <button className="btn btn-primary" disabled={busy} onClick={save}>
          {busy ? "Đang lưu…" : "Lưu hạn mức"}
        </button>
        {msg && <span className="muted small">{msg}</span>}
      </div>
      </>
      )}
    </div>
  );
}

export default function AdminUserDetail() {
  const { user: me } = useAuth();
  const canManage = canAdminWrite(me); // admin phụ chỉ xem
  const { userId } = useParams();
  const [params] = useSearchParams();
  const [d, setD] = useState(null);
  const [tab, setTab] = useState(() =>
    TABS.some(([k]) => k === params.get("tab")) ? params.get("tab") : "overview",
  );
  const [error, setError] = useState("");

  useEffect(() => {
    api.adminUserDetail(userId).then(setD).catch((e) => setError(e.message));
  }, [userId]);


  if (error) {
    return (
      <div className="admin-page">
        <p className="banner warn-banner" role="alert">{error}</p>
        <Link className="btn btn-ghost sm" to="/admin/users">← Về danh sách</Link>
      </div>
    );
  }
  if (!d) return <div className="admin-page"><p className="muted">Đang tải…</p></div>;

  const u = d.user;

  return (
    <div className="admin-page">
      <Link className="muted small" to="/admin/users">← Về danh sách người dùng</Link>

      <div className="detail-head">
        <div>
          <h1>{u.display_name || "(chưa đặt tên)"}</h1>
          <p className="muted">{u.email}</p>
        </div>
        <div className="detail-badges">
          <span className={`badge ${(ROLE_META[u.role] || ROLE_META.user).cls}`}>
            {(ROLE_META[u.role] || ROLE_META.user).label}
          </span>
          <span className={`badge ${u.is_active ? "approved" : "exported"}`}>
            {u.is_active ? "Hoạt động" : "Đã khóa"}
          </span>
          {d.quota && <QuotaBadge state={d.quota.state} pct={d.quota.worst_pct} />}
        </div>
      </div>

      <div className="auth-switch detail-tabs" role="tablist">
        {TABS.map(([k, l]) => (
          <button key={k} className={tab === k ? "active" : ""} onClick={() => setTab(k)}>
            {l}
          </button>
        ))}
      </div>

      {tab === "overview" && (
        <div className="metric-grid">
          <Metric label="Tổng giáo án">{nf.format(u.project_count)}</Metric>
          <Metric label="Tổng token">{nf.format(u.tokens_total)}</Metric>
          <Metric label="Chi phí tháng này">{usd(u.cost_month_usd)}</Metric>
          <Metric label="Tạo tài khoản">{fmtTime(u.created_at)}</Metric>
          <Metric label="Hoạt động gần nhất">{d.last_active ? fmtTime(d.last_active) : "—"}</Metric>
        </div>
      )}

      {tab === "quota" && <QuotaTab userId={userId} initial={d.quota} canManage={canManage} />}

      {tab === "lessons" && (
        <div className="admin-table-wrap">
          <table className="admin-table">
            <thead>
              <tr><th>Giáo án</th><th>Trạng thái</th><th className="num">Học liệu</th><th>Cập nhật</th></tr>
            </thead>
            <tbody>
              {d.lessons.map((le) => {
                const st = STATUS[le.status] || STATUS.draft;
                return (
                  <tr key={le.id}>
                    <td><strong>{le.title}</strong></td>
                    <td><span className={`badge ${st.cls}`}>{st.label}</span></td>
                    <td className="num">{le.material_count}</td>
                    <td className="muted small">{fmtTime(le.updated_at)}</td>
                  </tr>
                );
              })}
              {d.lessons.length === 0 && (
                <tr><td colSpan={4} className="muted" style={{ textAlign: "center", padding: "20px" }}>Chưa có giáo án.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      {tab === "ai" && (
        <div className="admin-table-wrap">
          <table className="admin-table">
            <thead>
              <tr><th>Thời gian</th><th>Tác vụ</th><th>Model</th><th className="num">Token</th><th className="num">Latency</th><th className="num">Cost</th><th>Trạng thái</th></tr>
            </thead>
            <tbody>
              {d.events.map((e) => (
                <tr key={e.id} className={e.ok ? "" : "locked"}>
                  <td className="muted small">{fmtTime(e.created_at)}</td>
                  <td className="muted small">{e.kind}</td>
                  <td className="small">{e.model}</td>
                  <td className="num">{nf.format(e.input_tokens)}/{nf.format(e.output_tokens)}</td>
                  <td className="num">{e.latency_ms ? secs(e.latency_ms) : "—"}</td>
                  <td className="num">{usd(e.cost_usd)}</td>
                  <td>
                    {!e.ok ? <span className="badge exported">{e.error_type || "lỗi"}</span>
                      : e.used_mock ? <span className="badge draft">mock</span>
                      : <span className="badge approved">OK</span>}
                  </td>
                </tr>
              ))}
              {d.events.length === 0 && (
                <tr><td colSpan={7} className="muted" style={{ textAlign: "center", padding: "20px" }}>Chưa có lượt gọi AI.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      {tab === "history" && (
        <div className="admin-table-wrap">
          <table className="admin-table">
            <thead>
              <tr><th>Thời gian</th><th>Người thực hiện</th><th>Hành động</th><th>Kết quả</th></tr>
            </thead>
            <tbody>
              {d.audit.map((a) => (
                <tr key={a.id}>
                  <td className="muted small">{fmtTime(a.created_at)}</td>
                  <td className="small">{a.actor_email || "—"}</td>
                  <td><span className="badge draft">{ACTION_LABEL[a.action] || a.action}</span></td>
                  <td><span className={`badge ${a.success ? "approved" : "exported"}`}>{a.success ? "Thành công" : "Thất bại"}</span></td>
                </tr>
              ))}
              {d.audit.length === 0 && (
                <tr><td colSpan={4} className="muted" style={{ textAlign: "center", padding: "20px" }}>Chưa có thao tác nào tác động tới user này.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
