import { useState } from "react";
import Icon from "./Icon.jsx";
import ProgressBar from "./ProgressBar.jsx";
import ChecklistItem from "./ChecklistItem.jsx";

// Danh sách kiểm tra: phản ánh kết quả "Kiểm tra chất lượng".
//  - items rỗng (chưa chấm) -> 0%, nhắc người dùng bấm kiểm tra;
//  - mỗi item: { id, label, done } -> done = tiêu chí đã đạt.
export default function ChecklistPanel({ items = [], defaultOpen = true }) {
  const [activeId, setActiveId] = useState(null);
  const [open, setOpen] = useState(defaultOpen);

  const doneCount = items.filter((i) => i.done).length;
  const pct = items.length ? Math.round((doneCount / items.length) * 100) : 0;

  return (
    <section className="panel cl-panel">
      <button
        type="button"
        className="panel-head"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        title={open ? "Thu gọn" : "Mở rộng"}
      >
        <span className="panel-title">Danh sách kiểm tra</span>
        <Icon name="chevronDown" className={`panel-caret${open ? "" : " closed"}`} />
      </button>
      {open && (
        <div className="panel-body">
          {items.length === 0 ? (
            <>
              <p className="cl-summary">
                Hoàn thành <b>0%</b>
              </p>
              <ProgressBar value={0} />
              <p className="muted small cl-empty-hint">
                Chưa có gì — bấm <b>“Kiểm tra chất lượng”</b> bên dưới để cập nhật.
              </p>
            </>
          ) : (
            <>
              <p className="cl-summary">
                Đã đạt{" "}
                <b>
                  {doneCount}/{items.length}
                </b>{" "}
                mục · <b>{pct}%</b>
              </p>
              <ProgressBar value={pct} />
              <ul className="cl-list">
                {items.map((it) => (
                  <ChecklistItem
                    key={it.id}
                    label={it.label}
                    done={it.done}
                    active={it.id === activeId}
                    onSelect={() => setActiveId(it.id)}
                  />
                ))}
              </ul>
            </>
          )}
        </div>
      )}
    </section>
  );
}
