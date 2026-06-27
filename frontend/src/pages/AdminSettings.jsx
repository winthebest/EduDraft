import { useEffect, useState } from "react";
import { api } from "../api.js";

const money = (n) => `$${Number(n).toFixed(5)}`;
const pct = (n) => `${(n * 100).toFixed(0)}%`;

const BASELINE_LABEL = {
  latency_p95_ms: ["Độ trễ p95 tối đa", (v) => `${(v / 1000).toFixed(0)}s`],
  success_rate: ["Tỉ lệ thành công tối thiểu", pct],
  mock_rate: ["Tỉ lệ rơi mock tối đa", pct],
  cost_per_gen_usd: ["Chi phí/lượt tối đa", (v) => `$${v}`],
};

export default function AdminSettings() {
  const [s, setS] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.adminSettings().then(setS).catch((e) => setError(e.message));
  }, []);


  return (
    <div className="admin-page">
      <div className="dash-welcome" style={{ marginBottom: 18 }}>
        <h1>Cài đặt</h1>
        <p>Đơn giá model và ngưỡng baseline đang áp dụng.</p>
      </div>

      {error && (
        <p className="banner warn-banner" role="alert">
          {error}
        </p>
      )}

      {!s ? (
        <p className="muted">Đang tải…</p>
      ) : (
        <>
          <h2 className="admin-sub">Đơn giá theo model (USD / 1K token)</h2>
          <div className="admin-table-wrap" style={{ marginBottom: 8 }}>
            <table className="admin-table">
              <thead>
                <tr><th>Model</th><th className="num">Giá input</th><th className="num">Giá output</th></tr>
              </thead>
              <tbody>
                {s.pricing.map((p) => (
                  <tr key={p.model}>
                    <td><strong>{p.model}</strong></td>
                    <td className="num">{money(p.input_per_1k)}</td>
                    <td className="num">{money(p.output_per_1k)}</td>
                  </tr>
                ))}
                <tr>
                  <td className="muted">Mặc định (model khác)</td>
                  <td className="num muted">{money(s.default_pricing.input_per_1k)}</td>
                  <td className="num muted">{money(s.default_pricing.output_per_1k)}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <p className="muted small">
            Sửa đơn giá trong <code>src/services/pricing.py</code> (chưa hỗ trợ chỉnh từ UI).
          </p>

          <h2 className="admin-sub">Ngưỡng baseline</h2>
          <div className="metric-grid">
            {Object.entries(s.baselines).map(([k, v]) => {
              const def = BASELINE_LABEL[k];
              return (
                <div className="metric-card" key={k}>
                  <small>{def ? def[0] : k}</small>
                  <strong>{def ? def[1](v) : v}</strong>
                </div>
              );
            })}
          </div>
          <p className="muted small" style={{ marginTop: 8 }}>
            Sửa baseline trong <code>src/services/metrics.py</code> (BASELINES).
          </p>

          <h2 className="admin-sub">Hạn mức mặc định (quota)</h2>
          <div className="metric-grid">
            <div className="metric-card">
              <small>Chế độ</small>
              <strong>
                {s.quota?.enforce ? (
                  <span className="badge exported">Đang chặn khi vượt</span>
                ) : (
                  <span className="badge draft">Chỉ theo dõi</span>
                )}
              </strong>
            </div>
            <div className="metric-card">
              <small>Chi phí mặc định</small>
              <strong>{s.quota?.default_cost_usd ? `$${s.quota.default_cost_usd}/tháng` : "∞"}</strong>
            </div>
            <div className="metric-card">
              <small>Token mặc định</small>
              <strong>{s.quota?.default_tokens ? `${s.quota.default_tokens}/tháng` : "∞"}</strong>
            </div>
            <div className="metric-card">
              <small>Giáo án mặc định</small>
              <strong>{s.quota?.default_lessons ? `${s.quota.default_lessons}/tháng` : "∞"}</strong>
            </div>
          </div>
          <p className="muted small" style={{ marginTop: 8 }}>
            Mặc định đặt qua biến môi trường <code>QUOTA_ENFORCE</code>,{" "}
            <code>QUOTA_DEFAULT_COST_USD</code>, <code>QUOTA_DEFAULT_TOKENS</code>,{" "}
            <code>QUOTA_DEFAULT_LESSONS</code>. Hạn mức riêng từng user chỉnh ở trang Chi tiết
            người dùng → tab Hạn mức.
          </p>
        </>
      )}
    </div>
  );
}
