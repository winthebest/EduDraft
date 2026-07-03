import { useEffect, useRef, useState } from "react";
import Icon from "./Icon.jsx";

// Dropdown "Chỉnh sửa nâng cao" trên thanh công cụ trang A4: gom các lối QUAY LẠI bước
// trước (sửa khung / chọn lại học liệu / sửa nội dung học liệu) để không bày nút rời.
// items: [{ label, onClick, disabled? }]
export default function AdvancedEditMenu({ items, disabled }) {
  const [open, setOpen] = useState(false);
  const ref = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    function onDown(e) {
      if (ref.current && !ref.current.contains(e.target)) setOpen(false);
    }
    function onKey(e) {
      if (e.key === "Escape") setOpen(false);
    }
    document.addEventListener("pointerdown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <div className="adv-edit-menu" ref={ref}>
      <button
        type="button"
        className="btn btn-sm btn-ghost adv-edit-btn"
        aria-haspopup="menu"
        aria-expanded={open}
        disabled={disabled}
        onClick={() => setOpen((v) => !v)}
      >
        <Icon name="edit" /> Chỉnh sửa nâng cao
        <svg className="adv-edit-caret" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M6 9l6 6 6-6" />
        </svg>
      </button>
      {open && (
        <div className="action-menu-pop adv-edit-pop" role="menu">
          {items.map((it, i) => (
            <button
              key={i}
              type="button"
              role="menuitem"
              className="action-menu-item"
              disabled={it.disabled}
              onClick={() => {
                setOpen(false);
                it.onClick();
              }}
            >
              {it.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
