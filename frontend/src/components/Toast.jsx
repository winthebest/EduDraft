import { useEffect } from "react";
import Icon from "./Icon.jsx";

// Toast phản hồi tạm thời (vd "Đã lưu draft") — nổi góc phải, tự tắt sau vài giây.
// type: "success" (mặc định) | "warn" — cảnh báo (phút vượt / khung lỗi) đổi icon + màu đỏ.
// items (tùy chọn): danh sách lỗi -> mỗi lỗi 1 dòng; phần tử dạng { text, target } sẽ BẤM ĐƯỢC
//   (gọi onItemClick(target) để cuộn tới ô tương ứng). Chuỗi thường thì chỉ hiển thị.
// duration <= 0 -> không tự tắt (cho danh sách lỗi đứng yên để người dùng bấm).
export default function Toast({ message, items, onClose, onItemClick, duration = 3500, type = "success" }) {
  const hasItems = Array.isArray(items) && items.length > 0;
  useEffect(() => {
    if ((!message && !hasItems) || duration <= 0) return undefined;
    const t = setTimeout(onClose, duration);
    return () => clearTimeout(t);
  }, [message, hasItems, duration, onClose]);

  if (!message && !hasItems) return null;
  const warn = type === "warn";
  return (
    <div
      className={`toast toast-${type}${hasItems ? " toast-multi" : ""}`}
      role={warn ? "alert" : "status"}
      aria-live={warn ? "assertive" : "polite"}
    >
      <Icon name={warn ? "warning" : "checkCircle"} />
      {hasItems ? (
        <div className="toast-body">
          {message && <span className="toast-title">{message}</span>}
          <ul className="toast-list">
            {items.map((it, i) => {
              const text = typeof it === "string" ? it : it.text;
              const target = typeof it === "object" ? it.target : null;
              const clickable = Boolean(target && onItemClick);
              return (
                <li key={i}>
                  {clickable ? (
                    <button type="button" className="toast-err" onClick={() => onItemClick(target)}>
                      <span className="toast-err-dot" />
                      <span className="toast-err-text">{text}</span>
                      <Icon name="chevronRight" />
                    </button>
                  ) : (
                    <span className="toast-err is-static">
                      <span className="toast-err-dot" />
                      <span className="toast-err-text">{text}</span>
                    </span>
                  )}
                </li>
              );
            })}
          </ul>
        </div>
      ) : (
        <span>{message}</span>
      )}
      <button type="button" className="toast-x" onClick={onClose} aria-label="Đóng">
        <Icon name="x" />
      </button>
    </div>
  );
}
