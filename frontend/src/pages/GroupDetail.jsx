import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api.js";
import ConfirmDialog from "../components/ConfirmDialog.jsx";
import Icon from "../components/Icon.jsx";
import { useAuth } from "../auth.jsx";
import { GROUP_ROLES } from "./Groups.jsx";

const POLL_MS = 13000; // polling tin nhắn/bình luận (12-15s theo quyết định đã chốt)

function RoleBadge({ role }) {
  const r = GROUP_ROLES[role];
  if (!r) return null;
  return <span className={`grp-role ${r.cls}`}>{r.label}</span>;
}

// Luồng tin nhắn dùng chung: kênh thảo luận tổ (projectId=null) & bình luận dưới 1 giáo án.
// Polling after_id: chỉ tải tin mới, dừng khi tab trình duyệt ẩn.
function MessageThread({ groupId, projectId = null, meId, compact = false }) {
  const [messages, setMessages] = useState(null);
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const lastIdRef = useRef(0);
  const listRef = useRef(null);

  const load = useCallback(
    async (initial = false) => {
      if (document.visibilityState === "hidden" && !initial) return;
      try {
        const rows = await api.groupMessages(groupId, {
          afterId: initial ? 0 : lastIdRef.current,
          projectId,
        });
        if (rows.length > 0) lastIdRef.current = rows[rows.length - 1].id;
        setMessages((prev) => (initial || prev === null ? rows : [...prev, ...rows]));
        if (rows.length > 0 && listRef.current) {
          // Tin mới -> cuộn xuống cuối (chỉ khung tin nhắn, không cuộn cả trang).
          requestAnimationFrame(() => {
            listRef.current.scrollTop = listRef.current.scrollHeight;
          });
        }
      } catch (e) {
        if (initial) setError(e.message);
      }
    },
    [groupId, projectId],
  );

  useEffect(() => {
    lastIdRef.current = 0;
    setMessages(null);
    load(true);
    const t = setInterval(() => load(false), POLL_MS);
    return () => clearInterval(t);
  }, [load]);

  async function send(e) {
    e.preventDefault();
    const content = text.trim();
    if (!content || sending) return;
    setSending(true);
    setError("");
    try {
      const msg = await api.postGroupMessage(groupId, content, projectId);
      lastIdRef.current = msg.id;
      setMessages((prev) => [...(prev || []), msg]);
      setText("");
    } catch (err) {
      setError(err.message || "Gửi không thành công.");
    } finally {
      setSending(false);
    }
  }

  return (
    <div className={`grp-chat${compact ? " compact" : ""}`}>
      <div className="grp-chat-list" ref={listRef}>
        {messages === null ? (
          <p className="muted small">Đang tải…</p>
        ) : messages.length === 0 ? (
          <p className="muted small">
            {projectId ? "Chưa có góp ý nào cho bài này." : "Chưa có tin nhắn — mở lời chào cả tổ nhé."}
          </p>
        ) : (
          messages.map((m) => (
            <div key={m.id} className={`grp-msg${m.user_id === meId ? " mine" : ""}`}>
              <div className="grp-msg-head">
                <strong>{m.user_id === meId ? "Bạn" : m.display_name}</strong>
                <span className="muted small">
                  {new Date(m.created_at).toLocaleString("vi-VN", { hour12: false })}
                </span>
              </div>
              <div className="grp-msg-body">{m.content}</div>
            </div>
          ))
        )}
      </div>
      {error && (
        <p className="banner warn-banner small" role="alert">
          {error}
        </p>
      )}
      <form className="grp-chat-input" onSubmit={send}>
        <input
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={projectId ? "Góp ý cho bài này…" : "Nhắn cả tổ…"}
          maxLength={2000}
        />
        <button type="submit" className="btn btn-primary" disabled={!text.trim() || sending}>
          <Icon name="send" />
        </button>
      </form>
    </div>
  );
}

export default function GroupDetail() {
  const { id } = useParams();
  const gid = Number(id);
  const navigate = useNavigate();
  const { user } = useAuth();
  const [detail, setDetail] = useState(null);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");
  const [tab, setTab] = useState("lessons"); // lessons | chat | members
  const [openComments, setOpenComments] = useState(null); // project_id đang mở bình luận
  const [busy, setBusy] = useState(""); // "dup-<pid>" | "unshare-<pid>" | "code" | ...
  const [confirm, setConfirm] = useState(null); // {title, message, action}

  const isLeader = detail?.my_role === "to_truong";

  const reload = useCallback(() => {
    api
      .groupDetail(gid)
      .then((d) => {
        setDetail(d);
        setError("");
      })
      .catch((e) => setError(e.message));
  }, [gid]);

  useEffect(reload, [reload]);

  async function run(key, fn, okMsg = "") {
    setBusy(key);
    setError("");
    setMsg("");
    try {
      await fn();
      if (okMsg) setMsg(okMsg);
      reload();
    } catch (e) {
      setError(e.message || "Thao tác không thành công.");
    } finally {
      setBusy("");
    }
  }

  async function duplicate(lesson) {
    setBusy(`dup-${lesson.project_id}`);
    setError("");
    try {
      const clone = await api.duplicateProject(lesson.project_id);
      navigate(`/projects/${clone.id}`);
    } catch (e) {
      setError(e.message || "Nhân bản không thành công.");
      setBusy("");
    }
  }

  function copyCode() {
    navigator.clipboard?.writeText(detail.invite_code).then(
      () => setMsg("Đã sao chép mã mời."),
      () => {},
    );
  }

  if (error && !detail) {
    return (
      <div>
        <p className="banner warn-banner" role="alert">{error}</p>
        <Link to="/app/groups" className="btn btn-ghost">← Về danh sách tổ</Link>
      </div>
    );
  }
  if (!detail) return <div className="proj-card skeleton" style={{ minHeight: 200 }} />;

  return (
    <div>
      <div className="grp-head">
        <div>
          <Link to="/app/groups" className="muted small">← Tổ chuyên môn</Link>
          <h1 className="grp-title">
            {detail.name} <RoleBadge role={detail.my_role} />
          </h1>
          {detail.description && <p className="muted">{detail.description}</p>}
        </div>
      </div>

      {error && <p className="banner warn-banner" role="alert">{error}</p>}
      {msg && <p className="banner ok-banner" role="status">{msg}</p>}

      <div className="detail-tabs" role="tablist" aria-label="Mục trong tổ">
        <button role="tab" aria-selected={tab === "lessons"} className={tab === "lessons" ? "active" : ""} onClick={() => setTab("lessons")}>
          Giáo án ({detail.lessons.length})
        </button>
        <button role="tab" aria-selected={tab === "chat"} className={tab === "chat" ? "active" : ""} onClick={() => setTab("chat")}>
          Thảo luận
        </button>
        <button role="tab" aria-selected={tab === "members"} className={tab === "members" ? "active" : ""} onClick={() => setTab("members")}>
          Thành viên ({detail.members.length})
        </button>
      </div>

      {tab === "lessons" && (
        <div className="grp-lessons">
          {detail.lessons.length === 0 && (
            <div className="dash-empty">
              <p>
                Chưa có giáo án nào trong tổ. Chia sẻ từ Trang chủ: menu ⋮ trên bài học →
                “Chia sẻ” → tab “Chia sẻ vào tổ”.
              </p>
            </div>
          )}
          {detail.lessons.map((l) => (
            <article key={l.project_id} className={`grp-lesson${l.pinned ? " pinned" : ""}`}>
              <div className="grp-lesson-main">
                <div className="grp-lesson-title">
                  {l.pinned && <span className="grp-pin" title="Tổ trưởng đã ghim">📌</span>}
                  <h3>{l.title}</h3>
                  {l.status === "approved" && (
                    <span className="badge approved" title="Tổ trưởng đã duyệt bài này">
                      ✓ Tổ trưởng đã duyệt
                    </span>
                  )}
                </div>
                <div className="grp-lesson-meta muted small">
                  Lớp {l.grade_level} &nbsp;•&nbsp; Chia sẻ bởi <b>{l.shared_by_name}</b>{" "}
                  <RoleBadge role={l.shared_by_role} />
                  &nbsp;•&nbsp; {new Date(l.created_at).toLocaleDateString("vi-VN")}
                </div>
                {l.note && <p className="grp-lesson-note">“{l.note}”</p>}
              </div>
              <div className="grp-lesson-actions">
                <button type="button" className="btn btn-sm btn-ghost" onClick={() => navigate(`/projects/${l.project_id}`)}>
                  <Icon name="eye" /> Xem
                </button>
                <button
                  type="button"
                  className="btn btn-sm btn-ghost"
                  disabled={busy === `dup-${l.project_id}`}
                  title="Tạo bản sao thuộc về bạn để chỉnh sửa"
                  onClick={() => duplicate(l)}
                >
                  <Icon name="file" /> {busy === `dup-${l.project_id}` ? "Đang nhân bản…" : "Nhân bản"}
                </button>
                <button
                  type="button"
                  className="btn btn-sm btn-ghost"
                  onClick={() => setOpenComments(openComments === l.project_id ? null : l.project_id)}
                >
                  💬 Bình luận
                </button>
                {isLeader && (
                  <>
                    <button
                      type="button"
                      className="btn btn-sm btn-ghost"
                      disabled={busy === `approve-${l.project_id}`}
                      onClick={() =>
                        run(`approve-${l.project_id}`, () => api.approveGroupLesson(gid, l.project_id))
                      }
                    >
                      <Icon name="check" /> {l.status === "approved" ? "Bỏ duyệt" : "Duyệt"}
                    </button>
                    <button
                      type="button"
                      className="btn btn-sm btn-ghost"
                      disabled={busy === `pin-${l.project_id}`}
                      onClick={() => run(`pin-${l.project_id}`, () => api.pinGroupLesson(gid, l.project_id))}
                    >
                      📌 {l.pinned ? "Bỏ ghim" : "Ghim"}
                    </button>
                  </>
                )}
                {(isLeader || l.shared_by === user?.id) && (
                  <button
                    type="button"
                    className="btn btn-sm btn-danger-ghost"
                    onClick={() =>
                      setConfirm({
                        title: "Gỡ bài khỏi tổ",
                        message: `Gỡ "${l.title}" khỏi tổ? Bình luận dưới bài cũng bị xóa. Bài gốc không bị ảnh hưởng.`,
                        action: () =>
                          run(`unshare-${l.project_id}`, () => api.unshareLessonFromGroup(gid, l.project_id)),
                      })
                    }
                  >
                    <Icon name="trash" /> Gỡ
                  </button>
                )}
              </div>
              {openComments === l.project_id && (
                <MessageThread groupId={gid} projectId={l.project_id} meId={user?.id} compact />
              )}
            </article>
          ))}
        </div>
      )}

      {tab === "chat" && <MessageThread groupId={gid} meId={user?.id} />}

      {tab === "members" && (
        <div className="grp-members">
          <div className="grp-invite">
            <div>
              <strong>Mã mời</strong>
              <p className="muted small">Gửi mã cho đồng nghiệp để họ tham gia tổ (vai trò GV mới).</p>
            </div>
            <code className="grp-code">{detail.invite_code}</code>
            <button type="button" className="btn btn-sm btn-ghost" onClick={copyCode}>
              Sao chép
            </button>
            {isLeader && (
              <button
                type="button"
                className="btn btn-sm btn-ghost"
                disabled={busy === "code"}
                title="Mã cũ hết hiệu lực ngay"
                onClick={() => run("code", () => api.regenerateGroupCode(gid), "Đã đổi mã mời — mã cũ hết hiệu lực.")}
              >
                Đổi mã
              </button>
            )}
          </div>

          {detail.members.map((m) => (
            <div key={m.user_id} className="share-row">
              <div className="share-who">
                <span className="share-avatar" aria-hidden="true">
                  {(m.display_name || m.email || "?").slice(0, 1).toUpperCase()}
                </span>
                <div>
                  <strong>
                    {m.display_name || m.email}
                    {m.user_id === user?.id && <span className="muted small"> (bạn)</span>}
                  </strong>
                  <span className="muted small">{m.email}</span>
                </div>
              </div>
              {isLeader && m.user_id !== user?.id ? (
                <select
                  className="grp-role-select"
                  value={m.role}
                  disabled={busy === `role-${m.user_id}`}
                  onChange={(e) =>
                    run(`role-${m.user_id}`, () => api.updateGroupMemberRole(gid, m.user_id, e.target.value))
                  }
                  aria-label={`Vai trò của ${m.display_name || m.email}`}
                >
                  <option value="to_truong">Tổ trưởng</option>
                  <option value="gv_lau_nam">GV lâu năm</option>
                  <option value="gv_moi">GV mới</option>
                </select>
              ) : (
                <RoleBadge role={m.role} />
              )}
              {(isLeader || m.user_id === user?.id) && (
                <button
                  type="button"
                  className="btn btn-sm btn-danger-ghost"
                  title={m.user_id === user?.id ? "Rời tổ" : "Xóa khỏi tổ"}
                  onClick={() =>
                    setConfirm({
                      title: m.user_id === user?.id ? "Rời tổ" : "Xóa thành viên",
                      message:
                        m.user_id === user?.id
                          ? `Rời tổ "${detail.name}"? Bài bạn đã chia sẻ vẫn còn trong tổ.`
                          : `Xóa ${m.display_name || m.email} khỏi tổ?`,
                      action: () =>
                        run(`rm-${m.user_id}`, async () => {
                          await api.removeGroupMember(gid, m.user_id);
                          if (m.user_id === user?.id) navigate("/app/groups");
                        }),
                    })
                  }
                >
                  <Icon name="trash" />
                </button>
              )}
            </div>
          ))}
        </div>
      )}

      <ConfirmDialog
        open={!!confirm}
        title={confirm?.title || ""}
        message={confirm?.message || ""}
        confirmLabel={confirm?.title || "Xác nhận"}
        danger
        onCancel={() => setConfirm(null)}
        onConfirm={() => {
          const a = confirm?.action;
          setConfirm(null);
          a?.();
        }}
      />
    </div>
  );
}
