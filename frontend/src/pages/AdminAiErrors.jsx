import { useEffect, useState } from "react";
import { api } from "../api.js";
import { formatDateTime } from "../utils/datetime.js";

const nf = new Intl.NumberFormat("vi-VN");
const pct = (n) => `${((n ?? 0) * 100).toFixed(1)}%`;
const secs = (ms) => `${((ms ?? 0) / 1000).toFixed(1)}s`;

function fmtTime(s) {
  try {
    return formatDateTime(s);
  } catch {
    return "";
  }
}

function Metric({ label, children, baseline, good }) {
  return (
    <div className="metric-card">
      <small>{label}</small>
      <strong>{children}</strong>
      {baseline != null && (
        <span className={`metric-base ${good ? "good" : "bad"}`}>mục tiêu {baseline}</span>
      )}
    </div>
  );
}

export default function AdminAiErrors() {
  const [k, setK] = useState(null);
  const [events, setEvents] = useState(null);
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");
  const pageSize = 25;

  useEffect(() => {
    api.adminAiErrors().then(setK).catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    api
      .adminUsageEvents({ page, page_size: pageSize, ok: false })
      .then(setEvents)
      .catch((e) => setError(e.message));
  }, [page]);


  const b = k?.baselines;
  const totalPages = events ? Math.max(1, Math.ceil(events.total / pageSize)) : 1;

  return (
    <div className="admin-page">
      <div className="dash-welcome" style={{ marginBottom: 18 }}>
        <h1>Lỗi & độ trễ</h1>
        <p>Độ ổn định và tốc độ của các lượt gọi AI.</p>
      </div>

      {error && (
        <p className="banner warn-banner" role="alert">
          {error}
        </p>
      )}

      {k && (
        <>
          <div className="metric-grid">
            <Metric label="Tỉ lệ lỗi">{pct(k.error_rate)}</Metric>
            <Metric label="Lỗi 24 giờ">{nf.format(k.errors_24h)}</Metric>
            <Metric
              label="Độ trễ p95"
              baseline={b ? secs(b.latency_p95_ms) : null}
              good={b ? k.latency_p95_ms <= b.latency_p95_ms : false}
            >
              {secs(k.latency_p95_ms)}
            </Metric>
            <Metric label="Độ trễ p50">{secs(k.latency_p50_ms)}</Metric>
            <Metric label="Độ trễ p99">{secs(k.latency_p99_ms)}</Metric>
            <Metric label="Tỉ lệ timeout">{pct(k.timeout_rate)}</Metric>
            <Metric label="Tỉ lệ lỗi JSON">{pct(k.invalid_json_rate)}</Metric>
          </div>

          {k.by_type.length > 0 && (
            <>
              <h2 className="admin-sub">Phân loại lỗi</h2>
              <div className="metric-grid">
                {k.by_type.map((t) => (
                  <Metric key={t.error_type} label={t.error_type}>{nf.format(t.count)}</Metric>
                ))}
              </div>
            </>
          )}
        </>
      )}

      <div className="dash-section-head" style={{ marginTop: 22 }}>
        <h2>Lượt gọi lỗi gần đây</h2>
      </div>

      {!events ? (
        <p className="muted">Đang tải…</p>
      ) : (
        <div className="admin-table-wrap">
          <table className="admin-table">
            <thead>
              <tr>
                <th>Thời gian</th>
                <th>User</th>
                <th>Tác vụ</th>
                <th>Model</th>
                <th>Loại lỗi</th>
                <th className="num">Latency</th>
                <th>Request ID</th>
              </tr>
            </thead>
            <tbody>
              {events.items.map((e) => (
                <tr key={e.id} className="locked">
                  <td className="muted small">{fmtTime(e.created_at)}</td>
                  <td className="small">{e.user_email || "—"}</td>
                  <td className="muted small">{e.kind}</td>
                  <td className="small">{e.model}{e.provider && <span className="muted small"> · {e.provider}</span>}</td>
                  <td><span className="badge exported">{e.error_type || "lỗi"}</span></td>
                  <td className="num">{e.latency_ms ? secs(e.latency_ms) : "—"}</td>
                  <td className="muted small">{e.request_id || "—"}</td>
                </tr>
              ))}
              {events.items.length === 0 && (
                <tr>
                  <td colSpan={7} className="muted" style={{ textAlign: "center", padding: "24px" }}>
                    Chưa ghi nhận lỗi nào.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      {events && totalPages > 1 && (
        <div className="dash-pagination" style={{ marginTop: 14 }}>
          <button type="button" className="page-btn muted" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
            ‹ Trước
          </button>
          <span className="muted small" style={{ alignSelf: "center" }}>
            Trang {page}/{totalPages} · {nf.format(events.total)} lỗi
          </span>
          <button type="button" className="page-btn muted" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>
            Sau ›
          </button>
        </div>
      )}
    </div>
  );
}
