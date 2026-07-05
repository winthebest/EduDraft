import { useEffect, useState } from "react";
import { api } from "../api.js";
import { formatDateTime } from "../utils/datetime.js";
import { useAuth, canAdminWrite } from "../auth.jsx";
import ConfirmDialog from "../components/ConfirmDialog.jsx";
import Icon from "../components/Icon.jsx";

const nf = new Intl.NumberFormat("vi-VN");
const ARCHIVE = "__archived__"; // tab Kho (tin đã giải quyết)

// Mỗi loại có màu + icon riêng để admin phân biệt nhanh hỗ trợ vs góp ý.
const TYPE_META = {
  support: {
    label: "Hỗ trợ",
    cls: "support",
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7">
        <circle cx="12" cy="12" r="9" />
        <circle cx="12" cy="12" r="3.5" />
        <path d="M5.6 5.6l3.3 3.3M15.1 15.1l3.3 3.3M18.4 5.6l-3.3 3.3M8.9 15.1l-3.3 3.3" />
      </svg>
    ),
  },
  feedback: {
    label: "Góp ý",
    cls: "feedback",
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7">
        <path d="M11 4H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-5" />
        <path d="M18.5 2.5a2.1 2.1 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5Z" />
      </svg>
    ),
  },
};

const ArchiveIcon = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7">
    <rect x="3" y="4" width="18" height="4" rx="1" />
    <path d="M5 8v11a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8" />
    <path d="M10 12h4" />
  </svg>
);

const TABS = [
  { key: "", label: "Tất cả", countKey: "all", unreadKey: "unread", cls: "" },
  { key: "support", label: "Hỗ trợ", countKey: "support", unreadKey: "unread_support", cls: "support" },
  { key: "feedback", label: "Góp ý", countKey: "feedback", unreadKey: "unread_feedback", cls: "feedback" },
  { key: ARCHIVE, label: "Kho", countKey: "archived", cls: "archived" },
];

function fmtTime(s) {
  try {
    return formatDateTime(s);
  } catch {
    return "";
  }
}

function senderOf(m) {
  if (m.kind === "feedback" && !m.user_id) return "Ẩn danh";
  return m.user_email || m.email || "—";
}

export default function AdminMessages() {
  const { user } = useAuth();
  const canManage = canAdminWrite(user); // admin phụ chỉ đọc tin, không trả lời/sửa/xóa
  const [tab, setTab] = useState("");
  const [data, setData] = useState(null);
  // Giữ riêng counts để số trên tab không nhấp nháy mỗi lần đổi tab/trang.
  const [counts, setCounts] = useState(null);
  const [page, setPage] = useState(1);
  const [nonce, setNonce] = useState(0); // ép tải lại sau khi lưu kho/khôi phục/xóa
  const [error, setError] = useState("");
  const [confirmDel, setConfirmDel] = useState(null); // tin đang chờ xác nhận xóa
  const [replyOpen, setReplyOpen] = useState(null); // id tin đang mở ô trả lời
  const [replyText, setReplyText] = useState("");
  const [replySaving, setReplySaving] = useState(false);
  const pageSize = 30;

  function openReply(m) {
    setReplyOpen(m.id);
    setReplyText(m.reply || "");
  }

  async function sendReply(m) {
    const text = replyText.trim();
    if (!text) return;
    setReplySaving(true);
    try {
      const updated = await api.adminReplyMessage(m.id, text);
      setData((d) => ({
        ...d,
        items: d.items.map((x) =>
          x.id === m.id ? { ...x, reply: updated.reply, replied_at: updated.replied_at, status: updated.status } : x,
        ),
      }));
      setReplyOpen(null);
      setReplyText("");
    } catch (e) {
      setError(e.message);
    } finally {
      setReplySaving(false);
    }
  }

  const isArchive = tab === ARCHIVE;

  useEffect(() => {
    setData(null);
    api
      .adminMessages(isArchive ? "" : tab, page, pageSize, isArchive)
      .then((d) => {
        setData(d);
        if (d.counts) setCounts(d.counts);
      })
      .catch((e) => setError(e.message));
  }, [tab, page, nonce]);

  useEffect(() => {
    setPage(1);
  }, [tab]);

  function reload() {
    setNonce((n) => n + 1);
  }

  // Đổi đã đọc/chưa đọc — cập nhật tại chỗ cho mượt (chỉ ở hộp thư).
  async function toggleRead(m) {
    const next = m.status === "read" ? "new" : "read";
    try {
      const updated = await api.adminMarkMessage(m.id, next);
      setData((d) => ({
        ...d,
        items: d.items.map((x) => (x.id === m.id ? { ...x, status: updated.status } : x)),
      }));
      setCounts((c) => {
        if (!c) return c;
        const delta = next === "read" ? -1 : 1;
        const key = m.kind === "support" ? "unread_support" : "unread_feedback";
        return {
          ...c,
          unread: Math.max(0, c.unread + delta),
          [key]: Math.max(0, c[key] + delta),
        };
      });
    } catch (e) {
      setError(e.message);
    }
  }

  // Đã giải quyết -> lưu Kho; trong Kho -> khôi phục về hộp thư (đánh dấu đã đọc).
  async function setStatus(m, status) {
    try {
      await api.adminMarkMessage(m.id, status);
      reload();
    } catch (e) {
      setError(e.message);
    }
  }

  async function doDelete(m) {
    setConfirmDel(null);
    try {
      await api.adminDeleteMessage(m.id);
      reload();
    } catch (e) {
      setError(e.message);
    }
  }

  const totalPages = data ? Math.max(1, Math.ceil(data.total / pageSize)) : 1;

  return (
    <div className="admin-page">
      <div className="dash-welcome" style={{ marginBottom: 18 }}>
        <h1>Hỗ trợ &amp; Góp ý</h1>
        <p>Hộp thư tiếp nhận yêu cầu hỗ trợ và góp ý do người dùng gửi về.</p>
      </div>

      <div className="msg-tabs" role="tablist" aria-label="Lọc theo loại">
        {TABS.map((t) => {
          const total = counts ? counts[t.countKey] : null;
          const unread = counts && t.unreadKey ? counts[t.unreadKey] : 0;
          return (
            <button
              key={t.key || "all"}
              type="button"
              role="tab"
              aria-selected={tab === t.key}
              className={`msg-tab${tab === t.key ? " active" : ""}${t.cls ? ` ${t.cls}` : ""}`}
              onClick={() => setTab(t.key)}
            >
              <span className="msg-tab-label">{t.label}</span>
              <span className="msg-tab-count">{total == null ? "–" : nf.format(total)}</span>
              {unread > 0 && <span className="msg-tab-unread">{nf.format(unread)} mới</span>}
            </button>
          );
        })}
      </div>

      {error && (
        <p className="banner warn-banner" role="alert">
          {error}
        </p>
      )}

      {!data ? (
        <p className="muted">Đang tải…</p>
      ) : data.items.length === 0 ? (
        <div className="admin-empty">
          <span className="admin-empty-ic">
            <Icon name="info" />
          </span>
          <div className="admin-empty-title">
            {isArchive ? "Kho trống" : "Chưa có tin nhắn nào"}
          </div>
          <p className="muted">
            {isArchive
              ? "Tin đã giải quyết sẽ được lưu vào đây."
              : "Khi người dùng gửi hỗ trợ hoặc góp ý, tin sẽ hiện ở đây."}
          </p>
        </div>
      ) : (
        <div className="msg-list">
          {data.items.map((m) => {
            const meta = TYPE_META[m.kind] || TYPE_META.support;
            const unread = m.status === "new";
            const canReply = !(m.kind === "feedback" && !m.user_id); // ẩn danh thì không trả lời được
            return (
              <article
                key={m.id}
                className={`msg-card ${meta.cls}${unread ? " unread" : ""}`}
              >
                <span className={`msg-ic ${meta.cls}`} aria-hidden="true">
                  {meta.icon}
                </span>
                <div className="msg-main">
                  <div className="msg-head">
                    <span className={`msg-type ${meta.cls}`}>{meta.label}</span>
                    {m.category && <span className="msg-cat">{m.category}</span>}
                    {unread && <span className="msg-new">Mới</span>}
                    {isArchive && <span className="msg-archived">Đã giải quyết</span>}
                    <span className="msg-time">{fmtTime(m.created_at)}</span>
                  </div>
                  <p className="msg-content">{m.content}</p>

                  {m.reply && replyOpen !== m.id && (
                    <div className="msg-reply">
                      <span className="msg-reply-label">
                        <Icon name="checkCircle" /> Đã phản hồi
                        {m.replied_at ? ` · ${fmtTime(m.replied_at)}` : ""}
                      </span>
                      <p className="msg-reply-text">{m.reply}</p>
                    </div>
                  )}

                  {replyOpen === m.id && (
                    <div className="msg-reply-box">
                      <textarea
                        className="msg-reply-input"
                        rows={3}
                        value={replyText}
                        onChange={(e) => setReplyText(e.target.value)}
                        placeholder="Nhập nội dung phản hồi gửi tới người dùng…"
                        autoFocus
                      />
                      <div className="msg-reply-actions">
                        <button
                          type="button"
                          className="btn btn-sm"
                          onClick={() => setReplyOpen(null)}
                          disabled={replySaving}
                        >
                          Hủy
                        </button>
                        <button
                          type="button"
                          className="btn btn-sm btn-primary"
                          onClick={() => sendReply(m)}
                          disabled={replySaving || !replyText.trim()}
                        >
                          <Icon name="send" /> {replySaving ? "Đang gửi…" : "Gửi phản hồi"}
                        </button>
                      </div>
                    </div>
                  )}

                  <div className="msg-foot">
                    <span className="msg-from">
                      <Icon name="login" />
                      {senderOf(m)}
                    </span>
                    {canManage && (
                    <div className="msg-actions">
                      {canReply && replyOpen !== m.id && (
                        <button
                          type="button"
                          className="btn btn-sm btn-primary"
                          onClick={() => openReply(m)}
                        >
                          <Icon name={m.reply ? "edit" : "send"} />
                          {m.reply ? "Sửa phản hồi" : "Trả lời"}
                        </button>
                      )}
                      {isArchive ? (
                        <button
                          type="button"
                          className="btn btn-sm"
                          onClick={() => setStatus(m, "read")}
                        >
                          <Icon name="arrowLeft" /> Khôi phục
                        </button>
                      ) : (
                        <>
                          <button
                            type="button"
                            className="btn btn-sm"
                            onClick={() => toggleRead(m)}
                          >
                            <Icon name={unread ? "check" : "eye"} />
                            {unread ? "Đánh dấu đã đọc" : "Đánh dấu chưa đọc"}
                          </button>
                          <button
                            type="button"
                            className="btn btn-sm btn-resolve"
                            onClick={() => setStatus(m, "archived")}
                          >
                            <Icon name="checkCircle" /> Đã giải quyết · Lưu kho
                          </button>
                        </>
                      )}
                      <button
                        type="button"
                        className="btn btn-sm btn-danger-ghost"
                        onClick={() => setConfirmDel(m)}
                      >
                        <Icon name="trash" /> Xóa
                      </button>
                    </div>
                    )}
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {data && totalPages > 1 && (
        <div className="dash-pagination" style={{ marginTop: 14 }}>
          <button
            type="button"
            className="page-btn muted"
            disabled={page <= 1}
            onClick={() => setPage((p) => p - 1)}
          >
            ‹ Trước
          </button>
          <span className="muted small" style={{ alignSelf: "center" }}>
            Trang {page}/{totalPages} · {nf.format(data.total)} tin
          </span>
          <button
            type="button"
            className="page-btn muted"
            disabled={page >= totalPages}
            onClick={() => setPage((p) => p + 1)}
          >
            Sau ›
          </button>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(confirmDel)}
        title="Xóa tin nhắn?"
        message="Tin nhắn sẽ bị xóa vĩnh viễn và không thể khôi phục."
        confirmLabel="Xóa"
        danger
        onConfirm={() => confirmDel && doDelete(confirmDel)}
        onCancel={() => setConfirmDel(null)}
      />
    </div>
  );
}
