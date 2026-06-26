import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import Icon from "../components/Icon.jsx";
import Toast from "../components/Toast.jsx";

export default function Support() {
  const { user } = useAuth();
  const [email, setEmail] = useState(user?.email || "");
  const [message, setMessage] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");

  async function submit(e) {
    e.preventDefault();
    if (!message.trim() || sending) return;
    setSending(true);
    setError("");
    try {
      await api.submitSupport({ email: email.trim(), message: message.trim() });
      setMessage("");
      setToast("Đã gửi yêu cầu hỗ trợ tới quản trị viên. Cảm ơn bạn!");
    } catch (err) {
      setError(err.message || "Gửi không thành công, vui lòng thử lại.");
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="contact-page">
      <div className="contact-grid">
        {/* Cột trái — thông tin liên hệ */}
        <aside className="contact-info">
          <span className="contact-kicker">Liên hệ</span>
          <h1 className="contact-title">Chúng tôi có thể giúp gì?</h1>
          <p className="contact-lead">
            Bạn có câu hỏi, cần trợ giúp hay muốn báo lỗi? Hãy gửi tin nhắn cho chúng tôi và
            chúng tôi sẽ phản hồi sớm nhất có thể.
          </p>

          <div className="contact-rows">
            <div className="contact-row">
              <span className="contact-row-ic">
                <Icon name="file" />
              </span>
              <div>
                <small>PHẢN HỒI</small>
                <span className="contact-row-text">
                  Tin nhắn gửi thẳng tới quản trị viên — họ sẽ xem và phản hồi sớm nhất có thể.
                </span>
              </div>
            </div>
            <div className="contact-row">
              <span className="contact-row-ic">
                <Icon name="edit" />
              </span>
              <div>
                <small>GÓP Ý</small>
                <Link to="/feedback">Gửi góp ý nhanh về sản phẩm</Link>
              </div>
            </div>
            <div className="contact-row">
              <span className="contact-row-ic">
                <Icon name="shield" />
              </span>
              <div>
                <small>TÀI KHOẢN &amp; HẠN MỨC</small>
                <Link to="/settings?tab=subscription">Xem gói dịch vụ của bạn</Link>
              </div>
            </div>
          </div>
        </aside>

        {/* Cột phải — form gửi tin nhắn */}
        <form className="contact-form card" onSubmit={submit}>
          <h2 className="contact-form-title">Gửi tin nhắn cho chúng tôi</h2>
          <div className="field">
            <label htmlFor="ct-email">Email</label>
            <input
              id="ct-email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="Email của bạn"
            />
          </div>
          <div className="field">
            <label htmlFor="ct-msg">Nội dung</label>
            <textarea
              id="ct-msg"
              rows={6}
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              placeholder="Nhập câu hỏi hoặc nội dung cần hỗ trợ. Nếu hỏi về tài khoản khác, vui lòng kèm email tài khoản đó."
            />
          </div>
          {error && (
            <p className="banner warn-banner" role="alert">
              <Icon name="warning" /> {error}
            </p>
          )}
          <div className="form-actions contact-actions">
            <button type="submit" className="btn btn-primary" disabled={!message.trim() || sending}>
              {sending ? <Icon name="clock" className="spin" /> : <Icon name="arrowRight" />}
              {sending ? "Đang gửi…" : "Gửi tin nhắn"}
            </button>
          </div>
        </form>
      </div>
      {toast && <Toast message={toast} onClose={() => setToast("")} />}
    </div>
  );
}
