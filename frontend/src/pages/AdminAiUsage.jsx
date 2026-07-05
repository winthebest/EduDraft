import { useEffect, useState } from "react";
import { api } from "../api.js";
import { formatDateTime } from "../utils/datetime.js";

const nf = new Intl.NumberFormat("vi-VN");
const pct = (n) => `${((n ?? 0) * 100).toFixed(1)}%`;
const usd = (n) => `$${(n ?? 0).toFixed(4)}`;
const secs = (ms) => `${((ms ?? 0) / 1000).toFixed(1)}s`;

function fmtTime(s) {
  try {
    return formatDateTime(s);
  } catch {
    return "";
  }
}

const FILTERS = {
  all: {},
  ok: { ok: true },
  error: { ok: false },
  mock: { mock: true },
  estimated: { estimated: true },
};

function Metric({ label, children }) {
  return (
    <div className="metric-card">
      <small>{label}</small>
      <strong>{children}</strong>
    </div>
  );
}

export default function AdminAiUsage() {
  const [m, setM] = useState(null);
  const [data, setData] = useState(null);
  const [filter, setFilter] = useState("all");
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");
  const pageSize = 25;

  useEffect(() => {
    api.metricsOverview().then(setM).catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    api
      .adminUsageEvents({ page, page_size: pageSize, ...FILTERS[filter] })
      .then(setData)
      .catch((e) => setError(e.message));
  }, [page, filter]);


  const totalPages = data ? Math.max(1, Math.ceil(data.total / pageSize)) : 1;

  function changeFilter(f) {
    setFilter(f);
    setPage(1);
  }

  return (
    <div className="admin-page">
      <div className="dash-welcome" style={{ marginBottom: 18 }}>
        <h1>Sử dụng AI</h1>
        <p>Hệ thống đang gọi AI như thế nào.</p>
      </div>

      {error && (
        <p className="banner warn-banner" role="alert">
          {error}
        </p>
      )}

      {m && (
        <div className="metric-grid">
          <Metric label="Tổng lượt gọi LLM">{nf.format(m.llm_calls_total)}</Metric>
          <Metric label="Lượt gọi hôm nay">{nf.format(m.llm_calls_today)}</Metric>
          <Metric label="Token hôm nay">{nf.format(m.tokens_today)}</Metric>
          <Metric label="Tỉ lệ thành công">{pct(m.success_rate)}</Metric>
          <Metric label="Tỉ lệ rơi mock">{pct(m.mock_rate)}</Metric>
        </div>
      )}

      <div className="dash-section-head" style={{ marginTop: 22 }}>
        <h2>Chi tiết lượt gọi</h2>
        <div className="dash-filter">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M22 3H2l8 9.5V20l4-2v-5.5L22 3Z" /></svg>
          <select value={filter} onChange={(e) => changeFilter(e.target.value)} aria-label="Lọc lượt gọi">
            <option value="all">Tất cả</option>
            <option value="ok">Thành công</option>
            <option value="error">Lỗi</option>
            <option value="mock">Dùng mock</option>
            <option value="estimated">Token ước lượng</option>
          </select>
        </div>
      </div>

      {!data ? (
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
                <th className="num">Token (in/out)</th>
                <th className="num">Latency</th>
                <th className="num">Cost</th>
                <th>Trạng thái</th>
                <th>Token</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((e) => (
                <tr key={e.id} className={e.ok ? "" : "locked"}>
                  <td className="muted small">{fmtTime(e.created_at)}</td>
                  <td className="small">{e.user_email || "—"}</td>
                  <td className="muted small">{e.kind}</td>
                  <td className="small">
                    {e.model}
                    {e.provider && <span className="muted small"> · {e.provider}</span>}
                  </td>
                  <td className="num">{nf.format(e.input_tokens)}/{nf.format(e.output_tokens)}</td>
                  <td className="num">{e.latency_ms ? secs(e.latency_ms) : "—"}</td>
                  <td className="num">{usd(e.cost_usd)}</td>
                  <td>
                    {!e.ok ? (
                      <span className="badge exported">{e.error_type || "lỗi"}</span>
                    ) : e.used_mock ? (
                      <span className="badge draft">mock</span>
                    ) : (
                      <span className="badge approved">OK</span>
                    )}
                  </td>
                  <td>
                    <span className={`badge ${e.tokens_estimated ? "draft" : "approved"}`}>
                      {e.tokens_estimated ? "ước lượng" : "thật"}
                    </span>
                  </td>
                </tr>
              ))}
              {data.items.length === 0 && (
                <tr>
                  <td colSpan={9} className="muted" style={{ textAlign: "center", padding: "24px" }}>
                    Chưa có lượt gọi nào. Số liệu sẽ xuất hiện khi hệ thống chạy với LLM thật.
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
            Trang {page}/{totalPages} · {nf.format(data.total)} lượt
          </span>
          <button type="button" className="page-btn muted" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>
            Sau ›
          </button>
        </div>
      )}
    </div>
  );
}
