import { useEffect, useState } from "react";
import Icon from "./Icon.jsx";
import ProgressBar from "./ProgressBar.jsx";

// Bảng KIỂM TRA CHẤT LƯỢNG ở bước Kiểm tra: rule checks (fail = chặn Hoàn tất, warn = nhắc)
// + "Cần rà soát" (rọi chỗ rủi ro cho GV, không chặn) + điểm mềm LLM (tư vấn).
// evaluation = null -> chưa chấm lần nào.
const STATUS_ICON = { fail: "warning", warn: "warning", pass: "checkCircle" };

// Nhãn loại flag + mức độ cho section "Cần rà soát".
const FLAG_KIND = {
  pthh: "Phương trình",
  dap_an: "Đáp án quiz",
  an_toan: "An toàn",
  so_lieu: "Số liệu",
  dieu_kien: "Điều kiện phản ứng",
  kien_thuc: "Kiến thức",
};
const FLAG_SEV = {
  high: { label: "Cần kiểm kỹ", cls: "high" },
  med: { label: "Nên rà", cls: "med" },
  low: { label: "Xác nhận", cls: "low" },
};

// Đổi "vị trí" kỹ thuật (procedure[0], quiz#3, objectives.kien_thuc…) sang chữ giáo viên hiểu.
const LOC_BASE = {
  procedure: "Hoạt động",
  chemical_equations: "Phương trình",
  quiz: "Câu hỏi",
  answer_key: "Đáp án",
  safety_notes: "Lưu ý an toàn",
  objectives: "Mục tiêu",
  materials: "Thiết bị & học liệu",
  key_concepts: "Kiến thức trọng tâm",
};
const prettyLoc = (s) =>
  String(s).replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());
function locLabel(loc) {
  if (!loc) return "";
  // "quiz#3" -> "Câu hỏi 3" (số id giữ nguyên, KHÔNG +1)
  let m = loc.match(/^([a-z_]+)#(.+)$/i);
  if (m) return `${LOC_BASE[m[1]] || prettyLoc(m[1])} ${m[2]}`;
  // "procedure[0]" / "chemical_equations[1]" -> +1 cho người đọc (mảng đếm từ 0)
  m = loc.match(/^([a-z_]+)\[(\d+)\]$/i);
  if (m) return `${LOC_BASE[m[1]] || prettyLoc(m[1])} ${Number(m[2]) + 1}`;
  // "objectives.kien_thuc" -> "Mục tiêu"
  m = loc.match(/^([a-z_]+)\./i);
  if (m) return LOC_BASE[m[1]] || prettyLoc(m[1]);
  return LOC_BASE[loc] || prettyLoc(loc);
}

function FlagRow({ f, status, onCheck, onDismiss, onReset }) {
  const sev = FLAG_SEV[f.severity] || FLAG_SEV.med;
  const done = Boolean(status);
  return (
    <li className={`ql-flag ql-flag-${sev.cls}${done ? " ql-flag-done" : ""}`}>
      <span className={`ql-flag-dot ql-flag-${sev.cls}`} aria-hidden="true" />
      <div className="ql-flag-body">
        <div className="ql-flag-top">
          <b>{FLAG_KIND[f.kind] || "Cần xem"}</b>
          <span className={`ql-flag-sev ql-flag-${sev.cls}`}>{sev.label}</span>
          {f.source === "ai" ? <span className="ql-flag-src">AI gợi ý</span> : null}
        </div>
        <span className="ql-flag-reason">{f.reason}</span>
        {f.evidence ? <span className="ql-flag-evi">“{f.evidence}”</span> : null}
        {f.location ? (
          <span className="ql-flag-loc muted small">
            <Icon name="search" /> {locLabel(f.location)}
          </span>
        ) : null}
      </div>
      {done ? (
        <div className="ql-flag-actions">
          <span className={`ql-flag-status ${status}`}>
            <Icon name={status === "checked" ? "checkCircle" : "check"} />
            {status === "checked" ? "Đã kiểm" : "Đã bỏ qua"}
          </span>
          <button type="button" className="ql-flag-btn ghost" onClick={onReset} title="Hoàn tác">
            Hoàn tác
          </button>
        </div>
      ) : (
        <div className="ql-flag-actions">
          <button type="button" className="ql-flag-btn ok" onClick={onCheck} title="Đã kiểm, ổn">
            <Icon name="check" /> Đã kiểm
          </button>
          <button type="button" className="ql-flag-btn ghost" onClick={onDismiss} title="Flag thừa, bỏ qua">
            Bỏ qua
          </button>
        </div>
      )}
    </li>
  );
}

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

export default function QualityPanel({ evaluation, onRun, running, onCollapse, onFlagFeedback }) {
  const checks = evaluation?.checks || [];
  const fails = checks.filter((c) => c.status === "fail");
  const warns = checks.filter((c) => c.status === "warn");
  const passCount = checks.filter((c) => c.status === "pass").length;
  const pct = checks.length ? Math.round((passCount / checks.length) * 100) : 0;
  const soft = evaluation?.soft;

  // "Cần rà soát": GV đánh dấu đã kiểm / bỏ qua. Seed từ feedback đã LƯU (giữ khi tải lại),
  // cập nhật lạc quan rồi persist qua onFlagFeedback. checked/dismissed = nhãn precision cho flywheel.
  const flags = evaluation?.flags || [];
  const [resolved, setResolved] = useState(() => evaluation?.feedback || {});
  useEffect(() => {
    setResolved(evaluation?.feedback || {});
  }, [evaluation]);
  const pendingFlags = flags.filter((f) => !resolved[f.id]);
  const mark = (id, statusVal) => {
    setResolved((m) => {
      const next = { ...m };
      if (statusVal === "reset") delete next[id];
      else next[id] = statusVal;
      return next;
    });
    onFlagFeedback?.(id, statusVal);
  };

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

          {flags.length > 0 && (
            <div className="ql-flags">
              <div className="ql-flags-head">
                <span><Icon name="search" /> Cần rà soát</span>
                <b>{pendingFlags.length > 0 ? `${pendingFlags.length} chỗ` : "Đã xong"}</b>
              </div>
              <p className="muted small ql-flags-sub">
                AI <b>không thẩm định đúng/sai</b> chuyên môn Hóa — đây là những chỗ rủi ro cao
                nên giáo viên kiểm chứng lại trước khi dùng.
              </p>
              <ul className="ql-flag-list">
                {flags.map((f) => (
                  <FlagRow
                    key={f.id}
                    f={f}
                    status={resolved[f.id]}
                    onCheck={() => mark(f.id, "checked")}
                    onDismiss={() => mark(f.id, "dismissed")}
                    onReset={() => mark(f.id, "reset")}
                  />
                ))}
              </ul>
            </div>
          )}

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
