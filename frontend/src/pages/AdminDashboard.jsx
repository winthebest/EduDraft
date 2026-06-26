import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import BarChart from "../components/BarChart.jsx";

const nf = new Intl.NumberFormat("vi-VN");
const usd = (n) => `$${(n ?? 0).toFixed(4)}`;
const pct = (n) => `${((n ?? 0) * 100).toFixed(1)}%`;
const secs = (ms) => `${((ms ?? 0) / 1000).toFixed(1)}s`;

const RANGES = [
  ["today", "Hôm nay"],
  ["7d", "7 ngày"],
  ["30d", "30 ngày"],
  ["month", "Tháng này"],
];

function trend(cur, prev) {
  if (prev == null || prev === 0) return null;
  const ch = (cur - prev) / prev;
  if (Math.abs(ch) < 0.005) return { pct: 0, dir: "flat" };
  return { pct: ch * 100, dir: ch > 0 ? "up" : "down" };
}

function TrendBadge({ t, goodUp }) {
  if (!t) return null;
  if (t.dir === "flat") return <span className="trend flat">≈ kỳ trước</span>;
  const good = t.dir === "up" ? goodUp : !goodUp;
  const arrow = t.dir === "up" ? "↑" : "↓";
  return (
    <span className={`trend ${good ? "good" : "bad"}`}>
      {arrow} {Math.abs(t.pct).toFixed(0)}% so kỳ trước
    </span>
  );
}

function Kpi({ label, value, tip, t, goodUp }) {
  return (
    <div className="metric-card">
      <small title={tip}>{label}</small>
      <strong>{value}</strong>
      <TrendBadge t={t} goodUp={goodUp} />
    </div>
  );
}

function OpMetric({ label, children, baseline, good, tip }) {
  return (
    <div className="metric-card">
      <small title={tip}>{label}</small>
      <strong>{children}</strong>
      {baseline != null && (
        <span className={`metric-base ${good ? "good" : "bad"}`}>mục tiêu {baseline}</span>
      )}
    </div>
  );
}

function ChartCard({ title, children }) {
  return (
    <div className="chart-card">
      <div className="chart-title">{title}</div>
      {children}
    </div>
  );
}

export default function AdminDashboard() {
  const [range, setRange] = useState("7d");
  const [dash, setDash] = useState(null);
  const [ts, setTs] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    setDash(null);
    setTs(null);
    Promise.all([api.adminDashboard(range), api.adminTimeseries(range)])
      .then(([d, t]) => {
        setDash(d);
        setTs(t);
      })
      .catch((e) => setError(e.message));
  }, [range]);


  const s = dash?.summary;
  const c = dash?.comparison;
  const b = dash?.baselines;

  return (
    <div className="admin-page">
      <div className="dash-section-head">
        <div className="dash-welcome">
          <h1>Bảng điều hành</h1>
          <p>Mức sử dụng, độ ổn định và chi phí AI của hệ thống.</p>
        </div>
        <div className="range-filter">
          {RANGES.map(([k, l]) => (
            <button key={k} className={range === k ? "active" : ""} onClick={() => setRange(k)}>
              {l}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <p className="banner warn-banner" role="alert">
          {error}
        </p>
      )}

      {!dash ? (
        <p className="muted">Đang tải…</p>
      ) : (
        <>
          {dash.alerts.length > 0 && (
            <div className="alert-list">
              {dash.alerts.map((a, i) => (
                <Link to={a.link} key={i} className={`alert-item ${a.level}`}>
                  <span className="alert-dot" />
                  <span>{a.message}</span>
                  <span className="alert-go">Điều tra →</span>
                </Link>
              ))}
            </div>
          )}

          {/* KPI tổng quan + so sánh kỳ trước */}
          <div className="metric-grid">
            <Kpi
              label="Người dùng hoạt động"
              tip="User có ≥1 lượt gọi AI hoặc tạo giáo án trong kỳ"
              value={nf.format(s.active_users)}
              t={trend(s.active_users, c.active_users)}
              goodUp
            />
            <Kpi
              label="Giáo án đã tạo"
              tip="Số giáo án được tạo trong kỳ"
              value={nf.format(s.lessons)}
              t={trend(s.lessons, c.lessons)}
              goodUp
            />
            <Kpi
              label="Tỉ lệ sinh thành công"
              tip="Lượt gọi LLM thành công / tổng lượt gọi thật (loại mock)"
              value={pct(s.success_rate)}
              t={trend(s.success_rate, c.success_rate)}
              goodUp
            />
            <Kpi
              label="Token đã dùng"
              tip="Tổng input + output token trong kỳ"
              value={nf.format(s.tokens)}
              t={trend(s.tokens, c.tokens)}
            />
            <Kpi
              label="Tổng chi phí AI"
              tip="Tổng cost ước tính theo model trong kỳ"
              value={usd(s.cost_usd)}
              t={trend(s.cost_usd, c.cost_usd)}
            />
            <Kpi
              label="Chi phí / giáo án"
              tip="Tổng cost / số giáo án tạo trong kỳ"
              value={usd(s.cost_per_lesson_usd)}
              t={trend(s.cost_per_lesson_usd, c.cost_per_lesson_usd)}
            />
          </div>

          {/* Chỉ số vận hành vs baseline */}
          <h2 className="admin-sub">Chỉ số vận hành (so với mục tiêu)</h2>
          <div className="metric-grid">
            <OpMetric
              label="Độ trễ p95"
              tip="p95 độ trễ lượt gọi thật thành công"
              baseline={b ? secs(b.latency_p95_ms) : null}
              good={b ? s.latency_p95_ms <= b.latency_p95_ms : false}
            >
              {secs(s.latency_p95_ms)}
            </OpMetric>
            <OpMetric label="Độ trễ p50" tip="p50 độ trễ lượt gọi thật">
              {secs(s.latency_p50_ms)}
            </OpMetric>
            <OpMetric
              label="Tỉ lệ thành công"
              baseline={b ? pct(b.success_rate) : null}
              good={b ? s.success_rate >= b.success_rate : false}
            >
              {pct(s.success_rate)}
            </OpMetric>
            <OpMetric
              label="Tỉ lệ rơi mock"
              tip="Lượt dùng mock / tổng lượt gọi"
              baseline={b ? pct(b.mock_rate) : null}
              good={b ? s.mock_rate <= b.mock_rate : false}
            >
              {pct(s.mock_rate)}
            </OpMetric>
            <OpMetric label="Tỉ lệ lỗi" tip="Lượt gọi thật thất bại / tổng lượt gọi thật">
              {pct(s.error_rate)}
            </OpMetric>
            <OpMetric label="Chi phí / lượt gọi" tip="Tổng cost / số lượt gọi thật thành công">
              {usd(s.cost_per_call_usd)}
            </OpMetric>
          </div>

          {/* Biểu đồ xu hướng theo ngày */}
          <h2 className="admin-sub">Xu hướng theo ngày</h2>
          <div className="chart-grid">
            <ChartCard title="Giáo án theo ngày">
              <BarChart data={(ts || []).map((d) => ({ date: d.date, value: d.lessons }))} color="#2563eb" fmt={nf.format} />
            </ChartCard>
            <ChartCard title="Người dùng hoạt động theo ngày">
              <BarChart data={(ts || []).map((d) => ({ date: d.date, value: d.active_users }))} color="#059669" fmt={nf.format} />
            </ChartCard>
            <ChartCard title="Token theo ngày">
              <BarChart data={(ts || []).map((d) => ({ date: d.date, value: d.tokens }))} color="#7c3aed" fmt={nf.format} />
            </ChartCard>
            <ChartCard title="Chi phí theo ngày">
              <BarChart data={(ts || []).map((d) => ({ date: d.date, value: d.cost }))} color="#ea580c" fmt={usd} />
            </ChartCard>
          </div>
        </>
      )}
    </div>
  );
}
