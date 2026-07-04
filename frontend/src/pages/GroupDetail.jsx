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
const initialOf = (s) => (s || "?").trim().slice(0, 1).toUpperCase();
const _pad2 = (n) => String(n).padStart(2, "0");
// "16:51 · 04/07/2026" — gọn hơn toLocaleString (bỏ giây, đủ 2 chữ số).
const fmtMsgTime = (iso) => {
  const d = new Date(iso);
  return `${_pad2(d.getHours())}:${_pad2(d.getMinutes())} · ${_pad2(d.getDate())}/${_pad2(d.getMonth() + 1)}/${d.getFullYear()}`;
};

// Composer auto-resize: cao theo nội dung, tối đa ~4 dòng rồi mới cuộn.
const COMPOSER_MAX_H = 112;
function autoGrowComposer(el) {
  if (!el) return;
  el.style.height = "auto";
  el.style.height = `${Math.min(el.scrollHeight, COMPOSER_MAX_H)}px`;
}

function MessageThread({ groupId, projectId = null, meId, meName = "", compact = false }) {
  const [messages, setMessages] = useState(null);
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const lastIdRef = useRef(0);
  const listRef = useRef(null);
  const inputRef = useRef(null);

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
      if (inputRef.current) inputRef.current.style.height = "auto"; // thu textarea về 1 dòng
    } catch (err) {
      setError(err.message || "Gửi không thành công.");
    } finally {
      setSending(false);
    }
  }

  return (
    <div className={`grp-chat${compact ? " compact" : " grp-chat-card"}`}>
      {!compact && (
        <div className="grp-chat-cardhead">
          <h3>Thảo luận nhóm</h3>
          <p>Chia sẻ thông báo, câu hỏi, tài liệu… với cả tổ.</p>
        </div>
      )}
      <div className="grp-chat-list" ref={listRef}>
        {messages === null ? (
          <p className="muted small grp-chat-status">Đang tải…</p>
        ) : messages.length === 0 ? (
          <div className="grp-chat-empty">
            <span className="grp-chat-empty-emoji" aria-hidden="true">👋</span>
            <strong>Chưa có tin nhắn nào</strong>
            <span>
              {projectId
                ? "Hãy gửi góp ý đầu tiên cho bài này."
                : "Hãy gửi lời chào hoặc chia sẻ thông báo đầu tiên cho tổ."}
            </span>
          </div>
        ) : (
          messages.map((m) => {
            const mine = m.user_id === meId;
            return (
              <div key={m.id} className={`grp-msg${mine ? " mine" : ""}`}>
                <span className="grp-msg-avatar" aria-hidden="true">
                  {initialOf(mine ? meName : m.display_name)}
                </span>
                <div className="grp-msg-main">
                  <div className="grp-msg-head">
                    <strong>{mine ? "Bạn" : m.display_name}</strong>
                    <span className="grp-msg-time">{fmtMsgTime(m.created_at)}</span>
                  </div>
                  <div className="grp-msg-body">{m.content}</div>
                </div>
              </div>
            );
          })
        )}
      </div>
      {error && (
        <p className="banner warn-banner small" role="alert">
          {error}
        </p>
      )}
      <form className="grp-composer" onSubmit={send}>
        <textarea
          ref={inputRef}
          className="grp-composer-input"
          rows={1}
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            autoGrowComposer(e.target);
          }}
          onKeyDown={(e) => {
            // Enter = gửi; Shift+Enter = xuống dòng (soạn nội dung dài).
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              send(e);
            }
          }}
          placeholder={projectId ? "Góp ý cho bài này…" : "Nhắn cả tổ… (Enter để gửi, Shift+Enter xuống dòng)"}
          maxLength={2000}
          aria-label="Nội dung tin nhắn"
        />
        <button type="submit" className="btn btn-primary grp-composer-send" disabled={sending}>
          <Icon name="send" /> <span className="grp-composer-send-label">Gửi</span>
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
  const pendingMembers = detail?.pending_members || []; // chờ duyệt (chỉ tổ trưởng nhận được)
  // Số liệu tổng quan cho panel phải (đều tính từ dữ liệu đã có, không gọi thêm API).
  const approvedCount = detail?.lessons.filter((l) => l.status === "approved").length || 0;
  const pinnedCount = detail?.lessons.filter((l) => l.pinned).length || 0;
  const leader = detail?.members.find((m) => m.role === "to_truong");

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

      {/* Bố cục 2 cột: nội dung chính (trái) + panel tổng quan/mã mời (phải) -> full màn, đỡ trống.
          Riêng tab Thảo luận: ẩn panel phải, cho khung chat giãn full cho dễ đọc/nhắn. */}
      <div className={`grp-layout${tab === "chat" ? " grp-layout-full" : ""}`}>
        <div className="grp-main">
      <div className="detail-tabs" role="tablist" aria-label="Mục trong tổ">
        <button role="tab" aria-selected={tab === "lessons"} className={tab === "lessons" ? "active" : ""} onClick={() => setTab("lessons")}>
          Giáo án ({detail.lessons.length})
        </button>
        <button role="tab" aria-selected={tab === "chat"} className={tab === "chat" ? "active" : ""} onClick={() => setTab("chat")}>
          Thảo luận
        </button>
        <button role="tab" aria-selected={tab === "members"} className={tab === "members" ? "active" : ""} onClick={() => setTab("members")}>
          Thành viên ({detail.members.length})
          {isLeader && pendingMembers.length > 0 && (
            <span className="grp-tab-badge" title="Yêu cầu tham gia đang chờ duyệt">
              {pendingMembers.length}
            </span>
          )}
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
                      className={`btn btn-sm btn-ghost${l.status === "approved" ? "" : " btn-approve"}`}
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
                <MessageThread
                  groupId={gid}
                  projectId={l.project_id}
                  meId={user?.id}
                  meName={user?.display_name || user?.email}
                  compact
                />
              )}
            </article>
          ))}
        </div>
      )}

      {tab === "chat" && (
        <MessageThread groupId={gid} meId={user?.id} meName={user?.display_name || user?.email} />
      )}

      {tab === "members" && (
        <div className="grp-members">
          {isLeader && pendingMembers.length > 0 && (
            <div className="grp-pending-list">
              <h4 className="grp-pending-head">
                ⏳ Yêu cầu tham gia ({pendingMembers.length})
                <span className="muted small"> — nhập mã mời, chờ bạn duyệt</span>
              </h4>
              {pendingMembers.map((m) => (
                <div key={m.user_id} className="share-row grp-pending-row">
                  <div className="share-who">
                    <span className="share-avatar" aria-hidden="true">
                      {(m.display_name || m.email || "?").slice(0, 1).toUpperCase()}
                    </span>
                    <div>
                      <strong>{m.display_name || m.email}</strong>
                      <span className="muted small">{m.email}</span>
                    </div>
                  </div>
                  <div className="grp-pending-actions">
                    <button
                      type="button"
                      className="btn btn-sm btn-approve"
                      disabled={busy === `approve-mem-${m.user_id}`}
                      onClick={() =>
                        run(
                          `approve-mem-${m.user_id}`,
                          () => api.approveGroupMember(gid, m.user_id),
                          `Đã duyệt ${m.display_name || m.email} vào tổ.`,
                        )
                      }
                    >
                      <Icon name="check" /> Duyệt
                    </button>
                    <button
                      type="button"
                      className="btn btn-sm btn-danger-ghost"
                      disabled={busy === `reject-mem-${m.user_id}`}
                      onClick={() =>
                        setConfirm({
                          title: "Từ chối yêu cầu",
                          message: `Từ chối yêu cầu tham gia của ${m.display_name || m.email}?`,
                          action: () =>
                            run(
                              `reject-mem-${m.user_id}`,
                              () => api.removeGroupMember(gid, m.user_id),
                              "Đã từ chối yêu cầu tham gia.",
                            ),
                        })
                      }
                    >
                      <Icon name="userMinus" /> Từ chối
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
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
              {/* Slot vai trò cố định chiều rộng -> select (tổ trưởng sửa) và badge (còn lại)
                  chiếm cùng chỗ, nút xóa các hàng thẳng cột. */}
              <div className="share-role">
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
              </div>
              {(isLeader || m.user_id === user?.id) && (
                (() => {
                  const isSelf = m.user_id === user?.id;
                  return (
                    <button
                      type="button"
                      className="btn btn-sm btn-danger-ghost grp-member-action"
                      title={isSelf ? "Rời khỏi tổ" : "Xóa thành viên khỏi tổ"}
                      onClick={() =>
                        setConfirm({
                          title: isSelf ? "Rời tổ" : "Xóa thành viên",
                          message: isSelf
                            ? `Rời tổ "${detail.name}"? Bài bạn đã chia sẻ vẫn còn trong tổ.`
                            : `Xóa ${m.display_name || m.email} khỏi tổ?`,
                          action: () =>
                            run(`rm-${m.user_id}`, async () => {
                              await api.removeGroupMember(gid, m.user_id);
                              if (isSelf) navigate("/app/groups");
                            }),
                        })
                      }
                    >
                      {/* Rời tổ (chính mình) -> icon cửa thoát; xóa người khác -> icon người + dấu trừ. */}
                      <Icon name={isSelf ? "logout" : "userMinus"} />
                      <span className="grp-member-action-label">{isSelf ? "Rời tổ" : "Xóa"}</span>
                    </button>
                  );
                })()
              )}
            </div>
          ))}
        </div>
      )}

        </div>{/* .grp-main */}

        {tab !== "chat" && (
        <aside className="grp-side">
          <div className="grp-side-card">
            <h4 className="grp-side-title">Tổng quan tổ</h4>
            <div className="grp-summary">
              <div className="grp-stat"><b>{detail.members.length}</b><span>Thành viên</span></div>
              <div className="grp-stat"><b>{detail.lessons.length}</b><span>Giáo án</span></div>
              <div className="grp-stat"><b>{approvedCount}</b><span>Đã duyệt</span></div>
              <div className="grp-stat"><b>{pinnedCount}</b><span>Đã ghim</span></div>
            </div>
            {leader && (
              <p className="grp-side-lead muted small">
                Tổ trưởng: <b>{leader.display_name || leader.email}</b>
              </p>
            )}
          </div>

          <div className="grp-side-card">
            <h4 className="grp-side-title">Mã mời</h4>
            <p className="muted small">Gửi mã cho đồng nghiệp để họ tham gia tổ (vai trò GV mới).</p>
            <code className="grp-code">{detail.invite_code}</code>
            <div className="grp-invite-actions">
              <button type="button" className="btn btn-sm grp-invite-copy" onClick={copyCode}>
                <Icon name="copy" /> Sao chép
              </button>
              {isLeader && (
                <button
                  type="button"
                  className="btn btn-sm btn-ghost"
                  disabled={busy === "code"}
                  title="Đổi mã — mã cũ hết hiệu lực ngay"
                  onClick={() => run("code", () => api.regenerateGroupCode(gid), "Đã đổi mã mời — mã cũ hết hiệu lực.")}
                >
                  <Icon name="refresh" /> Đổi mã
                </button>
              )}
            </div>
          </div>
        </aside>
        )}
      </div>{/* .grp-layout */}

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
