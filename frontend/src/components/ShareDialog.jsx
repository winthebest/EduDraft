import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { api } from "../api.js";
import Icon from "./Icon.jsx";

// Hộp thoại chia sẻ 1 giáo án: theo email (1-1, chỉ xem) hoặc vào tổ chuyên môn.
export default function ShareDialog({ project, onClose }) {
  const [tab, setTab] = useState("email"); // email | group
  const [email, setEmail] = useState("");
  const [shares, setShares] = useState(null);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  // Tab tổ chuyên môn
  const [groups, setGroups] = useState(null);
  const [groupId, setGroupId] = useState("");
  const [note, setNote] = useState("");
  const [groupMsg, setGroupMsg] = useState("");

  useEffect(() => {
    let cancelled = false;
    api
      .listShares(project.id)
      .then((rows) => !cancelled && setShares(rows))
      .catch((e) => !cancelled && setError(e.message));
    api
      .listGroups()
      .then((rows) => {
        if (cancelled) return;
        setGroups(rows);
        if (rows.length > 0) setGroupId(String(rows[0].id));
      })
      .catch(() => !cancelled && setGroups([]));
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

  async function shareToGroup(e) {
    e.preventDefault();
    if (!groupId || sending) return;
    setSending(true);
    setError("");
    setGroupMsg("");
    try {
      await api.shareLessonToGroup(Number(groupId), project.id, note.trim());
      const g = (groups || []).find((x) => String(x.id) === groupId);
      setGroupMsg(`Đã chia sẻ vào tổ “${g?.name || ""}”. Cả tổ xem được và góp ý ngay.`);
      setNote("");
    } catch (err) {
      setError(err.message || "Chia sẻ vào tổ không thành công.");
    } finally {
      setSending(false);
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

        <div className="detail-tabs share-tabs" role="tablist" aria-label="Cách chia sẻ">
          <button role="tab" aria-selected={tab === "email"} className={tab === "email" ? "active" : ""} onClick={() => setTab("email")}>
            Theo email
          </button>
          <button role="tab" aria-selected={tab === "group"} className={tab === "group" ? "active" : ""} onClick={() => setTab("group")}>
            Vào tổ chuyên môn
          </button>
        </div>

        {error && (
          <p className="banner warn-banner small" role="alert">
            <Icon name="warning" /> {error}
          </p>
        )}

        {tab === "email" && (
          <>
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
          </>
        )}

        {tab === "group" && (
          <>
            {groups === null ? (
              <p className="muted small">Đang tải danh sách tổ…</p>
            ) : groups.length === 0 ? (
              <p className="muted small">
                Bạn chưa ở trong tổ chuyên môn nào. Vào mục <b>Tổ chuyên môn</b> ở thanh bên để
                tạo tổ hoặc tham gia bằng mã mời.
              </p>
            ) : (
              <form className="share-group" onSubmit={shareToGroup}>
                <label className="muted small" htmlFor="share-group-sel">Chọn tổ</label>
                <select
                  id="share-group-sel"
                  className="modal-input"
                  value={groupId}
                  onChange={(e) => setGroupId(e.target.value)}
                >
                  {groups.map((g) => (
                    <option key={g.id} value={g.id}>
                      {g.name} ({g.member_count} thành viên)
                    </option>
                  ))}
                </select>
                <input
                  className="modal-input"
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  placeholder="Ghi chú cho tổ (VD: Nhờ mọi người góp ý phần Luyện tập)"
                  maxLength={2000}
                />
                <button type="submit" className="btn btn-primary" disabled={!groupId || sending}>
                  {sending ? <Icon name="clock" className="spin" /> : <Icon name="upload" />} Chia sẻ vào tổ
                </button>
              </form>
            )}
            {groupMsg && (
              <p className="banner ok-banner small" role="status">
                <Icon name="check" /> {groupMsg}
              </p>
            )}
          </>
        )}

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
