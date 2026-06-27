import { useEffect } from "react";
import Icon from "./Icon.jsx";

// Toast phản hồi tạm thời (vd "Đã lưu draft") — nổi góc phải, tự tắt sau vài giây.
// Thay cho banner ok cố định chiếm chỗ. Lỗi/cảnh báo quan trọng vẫn để banner riêng.
export default function Toast({ message, onClose, duration = 3500 }) {
  useEffect(() => {
    if (!message) return undefined;
    const t = setTimeout(onClose, duration);
    return () => clearTimeout(t);
  }, [message, duration, onClose]);

  if (!message) return null;
  return (
    <div className="toast" role="status" aria-live="polite">
      <Icon name="checkCircle" />
      <span>{message}</span>
      <button type="button" className="toast-x" onClick={onClose} aria-label="Đóng">
        <Icon name="x" />
      </button>
    </div>
  );
}
