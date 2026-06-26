import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { api } from "../api.js";
import Icon from "./Icon.jsx";

// Hộp thoại chia sẻ 1 giáo án cho người dùng khác (theo email). Hiện hỗ trợ quyền "Chỉ xem".
export default function ShareDialog({ project, onClose }) {
  const [email, setEmail] = useState("");
  const [shares, setShares] = useState(null);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    api
      .listShares(project.id)
      .then((rows) => !cancelled && setShares(rows))
      .catch((e) => !cancelled && setError(e.message));
    return () => {
      cancelled = true;
    };
  }, [project.id]);

  async function submit(e) {
    e.preventDefault();
    if (!email.trim() || sending) return;
    setSending(true);
    setError("");
    try {
      const row = await api.shareProject(project.id, email.trim(), "viewer");
      setShares((s) => [row, ...(s || []).filter((x) => x.id !== row.id)]);
      setEmail("");
    } catch (err) {
      setError(err.message || "Chia sẻ không thành công.");
    } finally {
      setSending(false);
    }
  }

  async function revoke(shareId) {
    try {
      await api.removeShare(project.id, shareId);
      setShares((s) => (s || []).filter((x) => x.id !== shareId));
    } catch (err) {
      setError(err.message || "Thu hồi không thành công.");
    }
  }

  return createPortal(
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal share-modal" role="dialog" aria-modal="true" onClick={(e) => e.stopPropagation()}>
        <h3>
          <Icon name="upload" /> Chia sẻ giáo án
        </h3>
        <p className="muted small share-sub">
          “{project.title}” — người được chia sẻ có thể <b>xem và tải</b> giáo án (chỉ xem).
        </p>

        <form className="share-add" onSubmit={submit}>
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Nhập email người nhận"
            autoFocus
          />
          <button type="submit" className="btn btn-primary" disabled={!email.trim() || sending}>
            {sending ? <Icon name="clock" className="spin" /> : <Icon name="plus" />} Chia sẻ
          </button>
        </form>

        {error && (
          <p className="banner warn-banner small" role="alert">
            <Icon name="warning" /> {error}
          </p>
        )}

        <div className="share-list">
          {shares === null ? (
            <p className="muted small">Đang tải…</p>
          ) : shares.length === 0 ? (
            <p className="muted small">Chưa chia sẻ với ai. Nhập email phía trên để bắt đầu.</p>
          ) : (
            shares.map((s) => (
              <div key={s.id} className="share-row">
                <div className="share-who">
                  <span className="share-avatar" aria-hidden="true">
                    {(s.display_name || s.email || "?").slice(0, 1).toUpperCase()}
                  </span>
                  <div>
                    <strong>{s.display_name || s.email}</strong>
                    {s.display_name && <span className="muted small">{s.email}</span>}
                  </div>
                </div>
                <span className="badge badge-reviewed share-role">Chỉ xem</span>
                <button
                  type="button"
                  className="btn btn-sm btn-danger-ghost"
                  onClick={() => revoke(s.id)}
                  title="Thu hồi chia sẻ"
                >
                  <Icon name="trash" />
                </button>
              </div>
            ))
          )}
        </div>

        <div className="modal-actions">
          <button type="button" className="btn btn-ghost" onClick={onClose}>
            Đóng
          </button>
        </div>
      </div>
    </div>,
    document.body,
  );
}
