import Icon from "./Icon.jsx";
import ProgressBar from "./ProgressBar.jsx";

// Bảng KIỂM TRA CHẤT LƯỢNG ở bước Kiểm tra: rule checks (fail = chặn Hoàn tất, warn = nhắc)
// + điểm mềm LLM (tư vấn). evaluation = null -> chưa chấm lần nào.
const STATUS_ICON = { fail: "warning", warn: "warning", pass: "checkCircle" };

function CheckRow({ c }) {
  return (
    <li className={`ql-check ql-${c.status}`}>
      <Icon name={STATUS_ICON[c.status] || "info"} />
      <div className="ql-check-body">
        <b>{c.label}</b>
        <span className="ql-msg">{c.message}</span>
        {c.evidence ? <span className="ql-evi">{c.evidence}</span> : null}
        {c.status !== "pass" && c.suggestion ? (
          <span className="ql-sug">→ {c.suggestion}</span>
        ) : null}
      </div>
    </li>
  );
}

function AxisRow({ a }) {
  const pct = Math.round((a.score / 5) * 100);
  const tone = a.score >= 4 ? "good" : a.score >= 3 ? "mid" : "low";
  return (
    <li className="ql-axis">
      <div className="ql-axis-head">
        <span>{a.label}</span>
        <b className={`ql-score ql-${tone}`}>{a.score}/5</b>
      </div>
      <div className="ql-bar">
        <span className={`ql-bar-fill ql-${tone}`} style={{ width: `${pct}%` }} />
      </div>
      {a.rationale ? <p className="ql-rat muted small">{a.rationale}</p> : null}
      {a.issues?.length ? (
        <ul className="ql-issues">
          {a.issues.map((it, i) => (
            <li key={i}>{it}</li>
          ))}
        </ul>
      ) : null}
    </li>
  );
}

export default function QualityPanel({ evaluation, onRun, running, onCollapse }) {
  const checks = evaluation?.checks || [];
  const fails = checks.filter((c) => c.status === "fail");
  const warns = checks.filter((c) => c.status === "warn");
  const passCount = checks.filter((c) => c.status === "pass").length;
  const pct = checks.length ? Math.round((passCount / checks.length) * 100) : 0;
  const soft = evaluation?.soft;

  return (
    <section className="card quality-panel">
      <div className="ql-head">
        {onCollapse && (
          <button
            type="button"
            className="ql-collapse"
            onClick={onCollapse}
            title="Thu gọn bảng kiểm tra"
            aria-label="Thu gọn bảng kiểm tra"
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M9 6l6 6-6 6" /></svg>
          </button>
        )}
        <span className="ql-head-ic" aria-hidden="true">
          <Icon name="shield" />
        </span>
        <div className="ql-head-text">
          <h3>Kiểm tra chất lượng</h3>
          <p className="ql-sub">
            Chấm tự động cấu trúc CV 5512, học liệu &amp; chuyên môn. <b>Lỗi đỏ</b> cần sửa
            trước khi Hoàn tất; cảnh báo vàng chỉ để tham khảo.
          </p>
        </div>
      </div>

      <button
        className={`btn block ql-run${evaluation ? "" : " btn-primary"}`}
        onClick={onRun}
        disabled={running}
      >
        {running ? <Icon name="clock" className="spin" /> : <Icon name="shield" />}
        {running ? "Đang chấm…" : evaluation ? "Kiểm tra lại" : "Kiểm tra chất lượng"}
      </button>

      {evaluation && (
        <div className="ql-result">
          <div className={`ql-verdict ${evaluation.ready ? "ok" : "bad"}`}>
            <Icon name={evaluation.ready ? "checkCircle" : "warning"} />
            <span>
              {evaluation.ready
                ? "Đạt yêu cầu cơ bản — có thể Hoàn tất."
                : `Chưa đạt — còn ${fails.length} lỗi cần sửa.`}
            </span>
          </div>

          {checks.length > 0 && (
            <div className="ql-checklist">
              <div className="ql-checklist-head">
                <span>Danh sách kiểm tra</span>
                <b>
                  {passCount}/{checks.length}
                </b>
              </div>
              <ProgressBar value={pct} />
              <ul className="ql-cl-list">
                {checks.map((c) => (
                  <li key={c.id} className={`ql-cl-item ql-cl-${c.status}`}>
                    <Icon name={c.status === "pass" ? "checkCircle" : c.status === "fail" ? "x" : "bang"} />
                    <span>{c.label}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {(fails.length > 0 || warns.length > 0) && (
            <ul className="ql-checks">
              {fails.map((c) => (
                <CheckRow key={c.id} c={c} />
              ))}
              {warns.map((c) => (
                <CheckRow key={c.id} c={c} />
              ))}
            </ul>
          )}
          {passCount > 0 && (
            <p className="muted small ql-passline">
              <Icon name="checkCircle" /> {passCount} tiêu chí đạt.
            </p>
          )}

          {soft && (soft.overall != null || soft.used_mock) && (
            <div className="ql-soft">
              <div className="ql-soft-head">
                <span>Đánh giá chuyên môn (AI)</span>
                {soft.overall != null ? (
                  <b className="ql-soft-overall">{soft.overall}/5</b>
                ) : null}
              </div>
              {soft.used_mock ? (
                <p className="muted small">
                  <Icon name="info" /> Chưa chấm được phần chuyên môn (chưa có API key thật hoặc
                  LLM lỗi). Phần kiểm tra cấu trúc ở trên vẫn có hiệu lực.
                </p>
              ) : (
                <ul className="ql-axes">
                  {soft.axes.map((a) => (
                    <AxisRow key={a.id} a={a} />
                  ))}
                </ul>
              )}
              <p className="muted small ql-disclaimer">
                Điểm AI chỉ để tham khảo, không chặn xuất — giáo viên vẫn là người quyết định.
              </p>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
