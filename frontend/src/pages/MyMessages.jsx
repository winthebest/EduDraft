import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { formatDateTime } from "../utils/datetime.js";
import Icon from "../components/Icon.jsx";

function fmtMsgTime(s) {
  try {
    return formatDateTime(s);
  } catch {
    return "";
  }
}

// Trang "Hỗ trợ & Góp ý của tôi": tin user đã gửi + phản hồi của admin (nếu có).
export default function MyMessages() {
  const [items, setItems] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .myMessages()
      .then(setItems)
      .catch((e) => {
        setError(e.message);
        setItems([]);
      });
  }, []);

  return (
    <div className="admin-page">
      <div className="dash-welcome" style={{ marginBottom: 18 }}>
        <h1>Hỗ trợ &amp; Góp ý</h1>
        <p>Các tin bạn đã gửi và phản hồi từ quản trị viên.</p>
      </div>

      {error && (
        <p className="banner warn-banner" role="alert">
          {error}
        </p>
      )}

      {items === null ? (
        <p className="muted">Đang tải…</p>
      ) : items.length === 0 ? (
        <div className="admin-empty">
          <span className="admin-empty-ic">
            <Icon name="info" />
          </span>
          <div className="admin-empty-title">Bạn chưa gửi tin nào</div>
          <p className="muted">
            Khi bạn gửi yêu cầu <Link to="/support">Hỗ trợ</Link> hoặc{" "}
            <Link to="/feedback">Góp ý</Link>, tin và phản hồi sẽ hiện ở đây.
          </p>
        </div>
      ) : (
        <div className="mymsg-list">
          {items.map((m) => (
            <article key={m.id} className="mymsg-card">
              <div className="mymsg-head">
                <span className={`mymsg-kind ${m.kind}`}>
                  {m.kind === "feedback" ? "Góp ý" : "Hỗ trợ"}
                </span>
                {m.category && <span className="mymsg-cat">{m.category}</span>}
                <span className={`mymsg-status ${m.reply ? "done" : "pending"}`}>
                  {m.reply ? "Đã phản hồi" : "Đang chờ xử lý"}
                </span>
                <span className="mymsg-time">{fmtMsgTime(m.created_at)}</span>
              </div>
              <p className="mymsg-content">{m.content}</p>
              {m.reply && (
                <div className="msg-reply">
                  <span className="msg-reply-label">
                    <Icon name="checkCircle" /> Phản hồi từ quản trị viên
                    {m.replied_at ? ` · ${fmtMsgTime(m.replied_at)}` : ""}
                  </span>
                  <p className="msg-reply-text">{m.reply}</p>
                </div>
              )}
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
