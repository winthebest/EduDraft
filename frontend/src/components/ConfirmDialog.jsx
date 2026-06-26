import { useEffect, useState } from "react";
import { createPortal } from "react-dom";

// Hộp xác nhận hành động. requireText: nếu set, phải gõ đúng chuỗi này mới bật nút xác nhận
// (vd nhập lại email khi xóa tài khoản — mục 4.3).
export default function ConfirmDialog({
  open,
  title,
  message,
  requireText,
  confirmLabel = "Xác nhận",
  danger = false,
  onConfirm,
  onCancel,
}) {
  const [val, setVal] = useState("");

  useEffect(() => {
    if (!open) setVal("");
  }, [open]);

  if (!open) return null;

  const ok = !requireText || val === requireText;

  return createPortal(
    <div className="modal-backdrop" onClick={onCancel}>
      <div className="modal" role="dialog" aria-modal="true" onClick={(e) => e.stopPropagation()}>
        <h3>{title}</h3>
        {message && <p className="muted">{message}</p>}
        {requireText && (
          <input
            className="modal-input"
            value={val}
            onChange={(e) => setVal(e.target.value)}
            placeholder={`Gõ "${requireText}" để xác nhận`}
            autoFocus
          />
        )}
        <div className="modal-actions">
          <button type="button" className="btn btn-ghost" onClick={onCancel}>
            Hủy
          </button>
          <button
            type="button"
            className={`btn ${danger ? "btn-danger" : "btn-primary"}`}
            disabled={!ok}
            onClick={onConfirm}
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>,
    document.body,
  );
}
