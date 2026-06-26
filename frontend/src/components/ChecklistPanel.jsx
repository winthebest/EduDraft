import { useMemo, useState } from "react";
import Icon from "./Icon.jsx";
import ProgressBar from "./ProgressBar.jsx";
import ChecklistItem from "./ChecklistItem.jsx";

// 12 mục theo cấu trúc giáo án CV 5512. Trạng thái done hiện là DEMO (7/12 = 58%);
// bấm vào ô tròn để đổi -> progress tự cập nhật. Sau này nối với dữ liệu thật của draft.
const DEFAULT_ITEMS = [
  { id: "info", label: "Thông tin chung", done: true },
  { id: "objectives", label: "Mục tiêu bài học", done: true },
  { id: "materials", label: "Thiết bị dạy học và học liệu", done: true },
  { id: "procedure", label: "Tiến trình dạy học", done: true },
  { id: "teacher", label: "Hoạt động của giáo viên", done: true },
  { id: "student", label: "Hoạt động của học sinh", done: true },
  { id: "assess", label: "Kiểm tra & đánh giá", done: true },
  { id: "appendix", label: "Phụ lục", done: false },
  { id: "reflect", label: "Điều chỉnh sau bài dạy", done: false },
  { id: "attach", label: "Tài liệu đính kèm", done: false },
  { id: "notes", label: "Ghi chú", done: false },
  { id: "finish", label: "Xem trước & hoàn tất", done: false },
];

export default function ChecklistPanel({ items: initial = DEFAULT_ITEMS, defaultOpen = true }) {
  const [items, setItems] = useState(initial);
  const [activeId, setActiveId] = useState(initial[0]?.id ?? null);
  const [open, setOpen] = useState(defaultOpen);

  const doneCount = useMemo(() => items.filter((i) => i.done).length, [items]);
  const pct = items.length ? Math.round((doneCount / items.length) * 100) : 0;

  const toggle = (id) =>
    setItems((arr) => arr.map((i) => (i.id === id ? { ...i, done: !i.done } : i)));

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
          <p className="cl-summary">
            Đã hoàn thành{" "}
            <b>
              {doneCount}/{items.length}
            </b>{" "}
            mục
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
                onToggle={() => toggle(it.id)}
              />
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
