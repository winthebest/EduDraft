import { useState } from "react";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import Icon from "../components/Icon.jsx";
import Toast from "../components/Toast.jsx";

const MAX = 1000;

const TYPES = [
  { key: "idea", label: "Ý tưởng", hint: "Ý tưởng nào sẽ giúp EduDraft tốt hơn? Nó phù hợp ở đâu trong quy trình của bạn?" },
  { key: "issue", label: "Lỗi", hint: "Mô tả lỗi bạn gặp: bạn đang làm gì, điều gì đã xảy ra?" },
  { key: "confusing", label: "Trải nghiệm khó hiểu", hint: "Chỗ nào gây bối rối hoặc khó dùng?" },
  { key: "output", label: "Chất lượng nội dung", hint: "Nội dung AI sinh ra chưa ổn ở điểm nào?" },
  { key: "other", label: "Khác", hint: "Bạn muốn chia sẻ điều gì với chúng tôi?" },
];

export default function Feedback() {
  const { user } = useAuth();
  const [email, setEmail] = useState(user?.email || "");
  const [anon, setAnon] = useState(false);
  const [type, setType] = useState("idea");
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");

  const active = TYPES.find((t) => t.key === type) || TYPES[0];

  function clearForm() {
    setText("");
    setType("idea");
    setAnon(false);
    setEmail(user?.email || "");
    setError("");
  }

  async function submit(e) {
    e.preventDefault();
    if (!text.trim() || sending) return;
    setSending(true);
    setError("");
    try {
      await api.submitFeedback({
        email: anon ? "" : email.trim(),
        anonymous: anon,
        category: active.label,
        content: text.trim(),
      });
      setText("");
      setType("idea");
      setAnon(false);
      setToast("Đã gửi góp ý tới quản trị viên. Cảm ơn bạn!");
    } catch (err) {
      setError(err.message || "Gửi không thành công, vui lòng thử lại.");
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="feedback-page">
      <div className="detail-head">
        <div>
          <h1>Gửi góp ý</h1>
          <p className="muted">
            Cho chúng tôi biết điều gì đang hữu ích, điều gì còn vướng, hay điều gì sẽ giúp
            EduDraft hợp với công việc của bạn hơn. Nếu để lại email, chúng tôi có thể hỏi
            thêm khi cần.
          </p>
        </div>
      </div>

      <form className="card feedback-card" onSubmit={submit}>
        <div className="field">
          <label htmlFor="fb-email">Email</label>
          <input
            id="fb-email"
            type="email"
            value={anon ? "" : user?.email || ""}
            disabled
            readOnly
            placeholder={anon ? "Ẩn danh — không đính kèm email" : "Email của bạn"}
          />
        </div>

        <label className={`fb-anon${anon ? " on" : ""}`}>
          <input type="checkbox" checked={anon} onChange={(e) => setAnon(e.target.checked)} />
          <span>
            <strong>Gửi ẩn danh</strong>
            <small>Email của bạn sẽ không được đính kèm vào góp ý này.</small>
          </span>
        </label>

        <div className="field">
          <label>Loại góp ý</label>
          <div className="fb-types">
            {TYPES.map((t) => (
              <button
                key={t.key}
                type="button"
                className={`fb-type${type === t.key ? " active" : ""}`}
                onClick={() => setType(t.key)}
              >
                {t.label}
              </button>
            ))}
          </div>
        </div>

        <div className="field">
          <label htmlFor="fb-text">Góp ý</label>
          <textarea
            id="fb-text"
            rows={6}
            maxLength={MAX}
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder={active.hint}
          />
          <div className="fb-counter">
            {text.length}/{MAX}
          </div>
        </div>

        {error && (
          <p className="banner warn-banner" role="alert">
            <Icon name="warning" /> {error}
          </p>
        )}
        <div className="form-actions feedback-actions">
          <button type="button" className="btn" onClick={clearForm} disabled={sending}>
            Xóa
          </button>
          <button type="submit" className="btn btn-primary" disabled={!text.trim() || sending}>
            {sending ? <Icon name="clock" className="spin" /> : <Icon name="arrowRight" />}
            {sending ? "Đang gửi…" : "Gửi góp ý"}
          </button>
        </div>
      </form>

      {toast && <Toast message={toast} onClose={() => setToast("")} />}
    </div>
  );
}
