import { useEffect, useState } from "react";
import Icon from "./Icon.jsx";
import ProgressBar from "./ProgressBar.jsx";

// Bảng RÀ SOÁT TRƯỚC KHI XUẤT: rule checks + "Cần rà soát" + điểm mềm LLM đều là tư vấn.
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

function teacherNotes(soft) {
  if (!soft?.axes?.length) return [];
  const notes = [];
  for (const axis of soft.axes) {
    for (const issue of axis.issues || []) {
      notes.push(issue);
      if (notes.length >= 5) return notes;
    }
  }
  if (notes.length === 0) {
    const best = soft.axes.find((a) => a.rationale);
    if (best) notes.push(best.rationale);
  }
  return notes;
}

function AxisDetail({ a }) {
  return (
    <li className="ql-axis-detail">
      <b>{a.label}</b>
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
  const notes = teacherNotes(soft);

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
          <h3>Rà soát trước khi xuất</h3>
          <p className="ql-sub">
            AI rà nhanh cấu trúc CV 5512, học liệu và vài điểm chuyên môn. Đây là gợi ý để giáo
            viên xem lại, không khóa việc xuất file.
          </p>
        </div>
      </div>

      <button
        className={`btn block ql-run${evaluation ? "" : " btn-primary"}`}
        onClick={onRun}
        disabled={running}
      >
        {running ? <Icon name="clock" className="spin" /> : <Icon name="shield" />}
        {running ? "Đang rà soát…" : evaluation ? "Rà soát lại" : "Rà soát nhanh"}
      </button>

      {evaluation && (
        <div className="ql-result">
          <div className={`ql-verdict ${evaluation.ready ? "ok" : "bad"}`}>
            <Icon name={evaluation.ready ? "checkCircle" : "warning"} />
            <span>
              {evaluation.ready
                ? "Không thấy vấn đề lớn — có thể xuất file."
                : `Có ${fails.length} điểm nên xem lại trước khi dùng trên lớp.`}
            </span>
          </div>

          {flags.length > 0 && (
            <div className="ql-flags">
              <div className="ql-flags-head">
                <span><Icon name="search" /> Cần rà soát</span>
                <b>{pendingFlags.length > 0 ? `${pendingFlags.length} chỗ` : "Đã xong"}</b>
              </div>
              <p className="muted small ql-flags-sub">
                AI không thay giáo viên thẩm định chuyên môn Hóa. Đây là những chỗ nên kiểm chứng
                lại trước khi dùng trên lớp.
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

          {soft && (soft.axes?.length > 0 || soft.used_mock) && (
            <div className="ql-soft">
              <div className="ql-soft-head">
                <span>AI gợi ý cần xem lại</span>
              </div>
              {soft.used_mock ? (
              <p className="muted small">
                  <Icon name="info" /> Chưa rà được phần chuyên môn bằng AI (chưa có API key thật
                  hoặc LLM lỗi). Danh sách gợi ý tự động ở trên vẫn dùng được.
                </p>
              ) : (
                <>
                  {notes.length > 0 ? (
                    <ul className="ql-ai-notes">
                      {notes.map((note, i) => (
                        <li key={i}>{note}</li>
                      ))}
                    </ul>
                  ) : (
                    <p className="muted small">AI chưa thấy điểm chuyên môn nổi bật cần nhắc.</p>
                  )}
                  <details className="ql-ai-details">
                    <summary>Xem phân tích chi tiết</summary>
                    <ul className="ql-axes">
                      {soft.axes.map((a) => (
                        <AxisDetail key={a.id} a={a} />
                      ))}
                    </ul>
                  </details>
                </>
              )}
              <p className="muted small ql-disclaimer">
                Gợi ý AI chỉ để tham khảo. Giáo viên vẫn là người quyết định nội dung cuối cùng.
              </p>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
