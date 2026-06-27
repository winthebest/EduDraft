import { useEffect, useRef, useState } from "react";
import Icon from "./Icon.jsx";

// Chip cảnh báo gọn (vd "Lưu ý an toàn", "Mock"): luôn có mặt nhưng chỉ chiếm 1 nhãn nhỏ;
// bấm mới bung popover chi tiết. Thay cho banner cảnh báo cố định chiếm cả dòng.
export default function InfoChip({ icon = "warning", label, tone = "warn", children }) {
  const [open, setOpen] = useState(false);
  const ref = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    const onDoc = (e) => {
      if (ref.current && !ref.current.contains(e.target)) setOpen(false);
    };
    const onEsc = (e) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", onDoc);
    document.addEventListener("keydown", onEsc);
    return () => {
      document.removeEventListener("mousedown", onDoc);
      document.removeEventListener("keydown", onEsc);
    };
  }, [open]);

  return (
    <div className={`info-chip-wrap${open ? " open" : ""}`} ref={ref}>
      <button
        type="button"
        className={`info-chip tone-${tone}`}
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
      >
        <Icon name={icon} />
        <span>{label}</span>
      </button>
      {open && <div className="info-chip-pop">{children}</div>}
    </div>
  );
}
