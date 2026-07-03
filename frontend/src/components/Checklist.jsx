import Icon from "./Icon.jsx";

const STATUS = {
  pass: { icon: "check", label: "Đạt" },
  warn: { icon: "bang", label: "Cảnh báo" },
  fail: { icon: "x", label: "Thiếu" },
};

export default function Checklist({ items }) {
  if (!items || items.length === 0) {
    return <p className="muted small">Chưa có checklist. Hãy tạo khung hoặc lưu draft.</p>;
  }
  const counts = items.reduce((a, i) => ((a[i.status] = (a[i.status] || 0) + 1), a), {});
  return (
    <div>
      <div className="chk-summary">
        <span className="chk-stat pass">
          <Icon name="check" /> {counts.pass || 0}
        </span>
        <span className="chk-stat warn">
          <Icon name="bang" /> {counts.warn || 0}
        </span>
        <span className="chk-stat fail">
          <Icon name="x" /> {counts.fail || 0}
        </span>
      </div>
      <ul className="chk-list">
        {items.map((it) => {
          const s = STATUS[it.status] || STATUS.warn;
          return (
            <li key={it.key} className={`chk-item ${it.status}`}>
              <div className="chk-head">
                <span className="chk-badge" title={s.label}>
                  <Icon name={s.icon} />
                </span>
                <span className="chk-label">{it.label}</span>
              </div>
              {it.explanation && <p className="chk-note">{it.explanation}</p>}
              {it.evidence && (
                <p className="chk-note">
                  <Icon name="clip" /> {it.evidence}
                </p>
              )}
              {it.suggestion && (
                <p className="chk-note suggest">
                  <Icon name="bulb" /> {it.suggestion}
                </p>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
