import { useEffect, useState } from "react";
import { api } from "../api.js";

const nf = new Intl.NumberFormat("vi-VN");
const usd = (n) => `$${(n ?? 0).toFixed(4)}`;

function Metric({ label, children, hint }) {
  return (
    <div className="metric-card">
      <small>{label}</small>
      <strong>{children}</strong>
      {hint && <span className="muted small">{hint}</span>}
    </div>
  );
}

function CostTable({ title, rows, cols }) {
  return (
    <>
      <h2 className="admin-sub">{title}</h2>
      <div className="admin-table-wrap" style={{ marginBottom: 8 }}>
        <table className="admin-table">
          <thead>
            <tr>
              {cols.map((c) => (
                <th key={c.key} className={c.num ? "num" : ""}>{c.label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i}>
                {cols.map((c) => (
                  <td key={c.key} className={c.num ? "num" : ""}>{c.render ? c.render(r) : r[c.key]}</td>
                ))}
              </tr>
            ))}
            {rows.length === 0 && (
              <tr>
                <td colSpan={cols.length} className="muted" style={{ textAlign: "center", padding: "18px" }}>
                  Chưa có dữ liệu.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </>
  );
}

export default function AdminAiCosts() {
  const [c, setC] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.adminAiCosts().then(setC).catch((e) => setError(e.message));
  }, []);


  return (
    <div className="admin-page">
      <div className="dash-welcome" style={{ marginBottom: 18 }}>
        <h1>Chi phí AI</h1>
        <p>Chi phí LLM hiện tại, dự báo và phân tích theo nhiều chiều.</p>
      </div>

      {error && (
        <p className="banner warn-banner" role="alert">
          {error}
        </p>
      )}

      {!c ? (
        <p className="muted">Đang tải…</p>
      ) : (
        <>
          <div className="metric-grid">
            <Metric label="Chi phí hôm nay">{usd(c.cost_today_usd)}</Metric>
            <Metric label="Chi phí tháng này">{usd(c.cost_month_usd)}</Metric>
            <Metric label="Dự báo cuối tháng" hint="ước tính tuyến tính">{usd(c.forecast_month_usd)}</Metric>
            <Metric label="Chi phí / lượt gọi" hint="tổng cost / lượt gọi thật">{usd(c.cost_per_call_usd)}</Metric>
            <Metric label="Chi phí / giáo án" hint="tổng cost / số giáo án có gọi AI">{usd(c.cost_per_lesson_usd)}</Metric>
          </div>

          <CostTable
            title="Chi phí theo model"
            rows={c.by_model}
            cols={[
              { key: "model", label: "Model" },
              { key: "calls", label: "Lượt gọi", num: true, render: (r) => nf.format(r.calls) },
              { key: "tokens", label: "Token", num: true, render: (r) => nf.format(r.tokens) },
              { key: "cost_usd", label: "Cost", num: true, render: (r) => usd(r.cost_usd) },
            ]}
          />

          <CostTable
            title="Chi phí theo người dùng (top 20)"
            rows={c.by_user}
            cols={[
              { key: "email", label: "Người dùng" },
              { key: "calls", label: "Lượt gọi", num: true, render: (r) => nf.format(r.calls) },
              { key: "cost_usd", label: "Cost", num: true, render: (r) => usd(r.cost_usd) },
            ]}
          />

          <CostTable
            title="Chi phí theo tác vụ"
            rows={c.by_operation}
            cols={[
              { key: "operation", label: "Tác vụ" },
              { key: "calls", label: "Lượt gọi", num: true, render: (r) => nf.format(r.calls) },
              { key: "cost_usd", label: "Cost", num: true, render: (r) => usd(r.cost_usd) },
            ]}
          />

          <CostTable
            title="Top giáo án tốn chi phí nhất"
            rows={c.top_lessons}
            cols={[
              { key: "title", label: "Giáo án" },
              { key: "owner_email", label: "Chủ sở hữu" },
              { key: "calls", label: "Lượt gọi", num: true, render: (r) => nf.format(r.calls) },
              { key: "cost_usd", label: "Cost", num: true, render: (r) => usd(r.cost_usd) },
            ]}
          />

          <p className="muted small" style={{ marginTop: 8 }}>
            Đơn giá theo model chỉnh trong <code>src/services/pricing.py</code>.
          </p>
        </>
      )}
    </div>
  );
}
