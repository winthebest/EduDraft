import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { useAuth, isAnyAdmin } from "../auth.jsx";
import { useGeneration } from "../generation.jsx";
import Toast from "./Toast.jsx";
import ScrollTopButton from "./ScrollTopButton.jsx";

const ic = {
  dashboard: (
    <svg viewBox="0 0 24 24"><rect x="3" y="3" width="7" height="7" /><rect x="14" y="3" width="7" height="7" /><rect x="3" y="14" width="7" height="7" /><rect x="14" y="14" width="7" height="7" /></svg>
  ),
  projects: <svg viewBox="0 0 24 24"><path d="M3 7h6l2 2h10v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z" /></svg>,
  settings: <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06A1.65 1.65 0 0 0 15 19.4a1.65 1.65 0 0 0-1 .6 1.65 1.65 0 0 0-.33 1.1V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.6 15a1.65 1.65 0 0 0-.6-1 1.65 1.65 0 0 0-1.1-.33H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.6a1.65 1.65 0 0 0 1-.6A1.65 1.65 0 0 0 10.33 3V3a2 2 0 1 1 4 0v.09A1.65 1.65 0 0 0 15 4.6a1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9c.36.16.67.37 1 .6.31.23.7.33 1.1.33H21a2 2 0 1 1 0 4h-.09A1.65 1.65 0 0 0 19.4 15Z" /></svg>,
  logout: <svg viewBox="0 0 24 24"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" /><path d="m16 17 5-5-5-5" /><path d="M21 12H9" /></svg>,
  profile: <svg viewBox="0 0 24 24"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" /><circle cx="12" cy="7" r="4" /></svg>,
  library: <svg viewBox="0 0 24 24"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" /><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2Z" /></svg>,
  editor: <svg viewBox="0 0 24 24"><path d="M12 20h9" /><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z" /></svg>,
  support: <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" /><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3" /><path d="M12 17h.01" /></svg>,
  ai: <svg viewBox="0 0 24 24"><rect x="4" y="4" width="16" height="16" rx="2" /><rect x="9" y="9" width="6" height="6" /><path d="M9 1v3M15 1v3M9 20v3M15 20v3M1 9h3M1 15h3M20 9h3M20 15h3" /></svg>,
  cost: <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9" /><path d="M12 7v10" /><path d="M14.5 9.3a2.6 2 0 0 0-2.5-1.3c-1.4 0-2.5.7-2.5 1.8 0 1 .8 1.5 2.5 1.7 1.7.2 2.5.8 2.5 1.8 0 1.1-1.1 1.8-2.5 1.8a2.6 2 0 0 1-2.5-1.3" /></svg>,
  alert: <svg viewBox="0 0 24 24"><path d="M10.3 3.6 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.6a2 2 0 0 0-3.4 0Z" /><path d="M12 9v4" /><path d="M12 17h.01" /></svg>,
  list: <svg viewBox="0 0 24 24"><path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01" /></svg>,
  crown: <svg viewBox="0 0 24 24"><path d="M5 18h14" /><path d="M4 8l4 3 4-6 4 6 4-3-1.6 8H5.6L4 8Z" /></svg>,
  lifebuoy: <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9" /><circle cx="12" cy="12" r="3.5" /><path d="M5.6 5.6l3.3 3.3M15.1 15.1l3.3 3.3M18.4 5.6l-3.3 3.3M8.9 15.1l-3.3 3.3" /></svg>,
  feedback: <svg viewBox="0 0 24 24"><path d="M11 4H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-5" /><path d="M18.5 2.5a2.1 2.1 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5Z" /></svg>,
  sliders: <svg viewBox="0 0 24 24"><line x1="4" y1="6" x2="20" y2="6" /><line x1="4" y1="12" x2="20" y2="12" /><line x1="4" y1="18" x2="20" y2="18" /><circle cx="9" cy="6" r="2" /><circle cx="15" cy="12" r="2" /><circle cx="8" cy="18" r="2" /></svg>,
  card: <svg viewBox="0 0 24 24"><rect x="2" y="5" width="20" height="14" rx="2" /><path d="M2 10h20" /></svg>,
};

// Nav của user thường. to=null => mục tĩnh (chưa có trang).
const USER_NAV = [
  { label: "Trang chủ", icon: ic.dashboard, to: "/app" },
  { label: "Hỗ trợ & Góp ý", icon: ic.support, to: "/my-messages" },
];

// Nav admin theo nhóm (Phương án 2).
const ADMIN_GROUPS = [
  { label: "Tổng quan", items: [{ label: "Bảng điều hành", icon: ic.dashboard, to: "/admin/dashboard" }] },
  {
    label: "Sản phẩm",
    items: [
      { label: "Người dùng", icon: ic.profile, to: "/admin/users" },
      { label: "Giáo án", icon: ic.editor, to: "/admin/lessons" },
      { label: "Học liệu", icon: ic.library, to: "/admin/resources" },
      { label: "Hỗ trợ & Góp ý", icon: ic.feedback, to: "/admin/messages" },
    ],
  },
  {
    label: "Vận hành AI",
    items: [
      { label: "Sử dụng AI", icon: ic.ai, to: "/admin/ai/usage" },
      { label: "Chi phí", icon: ic.cost, to: "/admin/ai/costs" },
      { label: "Lỗi & độ trễ", icon: ic.alert, to: "/admin/ai/errors" },
    ],
  },
  {
    label: "Hệ thống",
    items: [
      { label: "Nhật ký quản trị", icon: ic.list, to: "/admin/audit-logs" },
      { label: "Cài đặt", icon: ic.settings, to: "/admin/settings" },
    ],
  },
];

// Breadcrumb [nhóm, trang] cho route admin.
const ADMIN_CRUMBS = {
  "/admin/dashboard": ["Tổng quan", "Bảng điều hành"],
  "/admin/users": ["Sản phẩm", "Người dùng"],
  "/admin/lessons": ["Sản phẩm", "Giáo án"],
  "/admin/resources": ["Sản phẩm", "Học liệu"],
  "/admin/messages": ["Sản phẩm", "Hỗ trợ & Góp ý"],
  "/admin/ai/usage": ["Vận hành AI", "Sử dụng AI"],
  "/admin/ai/costs": ["Vận hành AI", "Chi phí"],
  "/admin/ai/errors": ["Vận hành AI", "Lỗi & độ trễ"],
  "/admin/audit-logs": ["Hệ thống", "Nhật ký quản trị"],
  "/admin/settings": ["Hệ thống", "Cài đặt"],
};

function userPageTitle(path) {
  if (path === "/app") return "Trang chủ";
  if (path === "/projects/new") return "Tạo bài học mới";
  if (path.startsWith("/projects/")) return "Trình soạn giáo án";
  if (path === "/my-messages") return "Hỗ trợ & Góp ý";
  if (path === "/settings") return "Cài đặt";
  if (path === "/support") return "Hỗ trợ";
  if (path === "/feedback") return "Gửi góp ý";
  return "EduDraft AI";
}

// [root, current] cho breadcrumb — admin: nhóm › trang; user: EduDraft AI › trang.
function crumbFor(path) {
  if (ADMIN_CRUMBS[path]) return ADMIN_CRUMBS[path];
  return ["EduDraft AI", userPageTitle(path)];
}

export default function Shell({ children }) {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  // Thu gọn sidebar (desktop) -> rail chỉ icon. Nhớ lựa chọn qua localStorage.
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem("sb_collapsed") === "1");
  useEffect(() => {
    localStorage.setItem("sb_collapsed", collapsed ? "1" : "0");
  }, [collapsed]);
  const [menuOpen, setMenuOpen] = useState(false);
  const [toast, setToast] = useState("");
  const accountRef = useRef(null);

  // Thông báo (phản hồi của admin) cho chuông.
  const [notifs, setNotifs] = useState({ items: [], unread: 0 });
  const [bellOpen, setBellOpen] = useState(false);
  const bellRef = useRef(null);
  // Thông báo "đã sinh xong" phía client (toàn cục, sống qua điều hướng) — gộp vào chuông.
  const { doneNotifs, doneUnread, clearDoneUnread } = useGeneration();
  const totalUnread = (notifs.unread || 0) + (doneUnread || 0);

  // Tải thông báo khi vào app + định kỳ 60s để badge cập nhật khi admin vừa trả lời.
  useEffect(() => {
    let cancelled = false;
    const load = () =>
      api
        .notifications()
        .then((d) => {
          if (!cancelled) setNotifs(d);
        })
        .catch(() => {});
    load();
    const t = setInterval(load, 60000);
    return () => {
      cancelled = true;
      clearInterval(t);
    };
  }, []);

  // Mở chuông: tải mới + đánh dấu đã xem (tắt badge).
  async function toggleBell() {
    const next = !bellOpen;
    setBellOpen(next);
    if (!next) return;
    clearDoneUnread(); // mở chuông -> coi như đã xem các thông báo "đã sinh xong"
    try {
      const d = await api.notifications();
      setNotifs(d);
      if (d.unread > 0) {
        await api.markNotificationsRead();
        setNotifs((n) => ({ ...n, unread: 0 }));
      }
    } catch {
      /* mạng lỗi -> giữ nguyên */
    }
  }

  // Đóng chuông khi click ra ngoài / Escape.
  useEffect(() => {
    if (!bellOpen) return undefined;
    function onDown(e) {
      if (bellRef.current && !bellRef.current.contains(e.target)) setBellOpen(false);
    }
    function onKey(e) {
      if (e.key === "Escape") setBellOpen(false);
    }
    document.addEventListener("pointerdown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [bellOpen]);

  const isAdmin = isAnyAdmin(user); // admin chính + admin phụ đều dùng giao diện quản trị
  const isViewer = user?.role === "admin_viewer"; // admin phụ: chỉ xem
  const isAdminPath = pathname.startsWith("/admin");
  const [crumbRoot, crumbCur] = crumbFor(pathname);

  async function handleLogout() {
    setMenuOpen(false);
    await logout();
    navigate("/login");
  }

  function goSettings(tab) {
    setMenuOpen(false);
    navigate(tab ? `/settings?tab=${tab}` : "/settings");
  }

  // Close the account menu on outside click or Escape.
  useEffect(() => {
    if (!menuOpen) return undefined;
    function onPointerDown(e) {
      if (accountRef.current && !accountRef.current.contains(e.target)) {
        setMenuOpen(false);
      }
    }
    function onKeyDown(e) {
      if (e.key === "Escape") setMenuOpen(false);
    }
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [menuOpen]);

  return (
    <div className={`app-shell${open ? " sb-open" : ""}${collapsed ? " sb-collapsed" : ""}`}>
      <aside className="sb">
        <div className="sb-top">
          <Link to={isAdmin ? "/admin/dashboard" : "/app"} className="sb-brand" aria-label="EduDraft AI — home">
            <img src="/edudraft_icon.png" alt="" className="sb-brand-img" aria-hidden="true" />
            <span className="sb-brand-name">EduDraft <small>AI</small></span>
          </Link>
          <button
            type="button"
            className="sb-toggle"
            onClick={() => setCollapsed((v) => !v)}
            title={collapsed ? "Mở rộng thanh bên" : "Thu gọn thanh bên"}
            aria-label={collapsed ? "Mở rộng thanh bên" : "Thu gọn thanh bên"}
          >
            <svg className="sb-toggle-ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
              <rect x="3" y="3" width="18" height="18" rx="2.5" />
              <line x1="9.5" y1="3" x2="9.5" y2="21" />
            </svg>
          </button>
        </div>

        <nav className="sb-nav" aria-label="Primary">
          {isAdmin
            ? ADMIN_GROUPS.map((group) => (
                <div key={group.label} className="sb-nav-group">
                  <div className="sb-nav-label">{group.label}</div>
                  {group.items.map((item) => (
                    <Link
                      key={item.to}
                      to={item.to}
                      title={item.label}
                      className={`sb-link${pathname === item.to ? " active" : ""}`}
                    >
                      {item.icon}
                      <span>{item.label}</span>
                    </Link>
                  ))}
                </div>
              ))
            : USER_NAV.map((item) => (
                <Link key={item.to} to={item.to} title={item.label} className={`sb-link${item.to === pathname ? " active" : ""}`}>
                  {item.icon}
                  <span>{item.label}</span>
                </Link>
              ))}
        </nav>

        <div className="sb-foot">
          {!isAdmin && (
            <button
              type="button"
              className="sb-upgrade"
              onClick={() => navigate("/settings?tab=subscription")}
            >
              <div className="sb-upgrade-title">
                <span className="sb-upgrade-ic">{ic.crown}</span>
                <span>
                  Nâng cấp Pro
                  <small>Dùng không giới hạn</small>
                </span>
              </div>
            </button>
          )}

          {/* Gửi hỗ trợ/góp ý là kênh của người dùng; admin đọc ở /admin/messages. */}
          {!isAdmin && (
            <>
              <Link to="/support" title="Hỗ trợ" className={`sb-link${pathname === "/support" ? " active" : ""}`}>
                {ic.lifebuoy}
                <span>Hỗ trợ</span>
              </Link>
              <Link to="/feedback" title="Gửi góp ý" className={`sb-link${pathname === "/feedback" ? " active" : ""}`}>
                {ic.feedback}
                <span>Gửi góp ý</span>
              </Link>
            </>
          )}

          <div className="sb-account" ref={accountRef}>
            {menuOpen && (
              <div className="sb-account-menu" role="menu">
                <div className="sb-account-menu-head">
                  <span className="sb-avatar" aria-hidden="true" />
                  <div className="sb-account-info">
                    <strong>{user?.display_name || "Giáo viên"}</strong>
                    <span>{user?.email || ""}</span>
                    {isViewer && <span className="badge exported" style={{ marginTop: 4, alignSelf: "flex-start" }}>Chế độ chỉ xem</span>}
                  </div>
                </div>
                <div className="tb-menu-sep" />
                <button type="button" className="tb-menu-item" role="menuitem" onClick={() => goSettings()}>
                  {ic.settings}
                  <span>Cài đặt</span>
                </button>
                <button type="button" className="tb-menu-item" role="menuitem" onClick={() => goSettings("preferences")}>
                  {ic.sliders}
                  <span>Tùy chọn</span>
                </button>
                <button type="button" className="tb-menu-item" role="menuitem" onClick={() => goSettings("subscription")}>
                  {ic.card}
                  <span>Gói dịch vụ</span>
                </button>
                <div className="tb-menu-sep" />
                <button type="button" className="tb-menu-item danger" role="menuitem" onClick={handleLogout}>
                  {ic.logout}
                  <span>Đăng xuất</span>
                </button>
              </div>
            )}
            <button
              type="button"
              className="sb-account-btn"
              onClick={() => setMenuOpen((v) => !v)}
              aria-haspopup="menu"
              aria-expanded={menuOpen}
              title="Tài khoản"
            >
              <span className="sb-avatar" aria-hidden="true" />
              <span className="sb-account-info">
                <strong>{user?.display_name || "Giáo viên"}</strong>
                <span>{user?.email || ""}</span>
              </span>
              <span className={`sb-account-chevron${menuOpen ? " open" : ""}`} aria-hidden="true" />
            </button>
          </div>
        </div>
      </aside>

      {open && <div className="sb-backdrop" onClick={() => setOpen(false)} aria-hidden="true" />}

      <main className="app-main">
        <header className="app-topbar">
          <div className="tb-left">
            <button className="tb-hamburger" aria-label="Mở/đóng menu" onClick={() => setOpen((v) => !v)}>
              <span /><span /><span />
            </button>
            <nav className="tb-crumb" aria-label="Breadcrumb">
              <span className="tb-crumb-root">{crumbRoot}</span>
              <span className="tb-crumb-sep" aria-hidden="true">›</span>
              <span className="tb-crumb-cur">{crumbCur}</span>
            </nav>
          </div>
          <div className="tb-brand" aria-hidden="true">
            <span className="tb-brand-ic">
              <img src="/edudraft_icon.png" alt="" className="tb-brand-img" />
            </span>
            <span>{isAdminPath ? "Trung tâm quản trị" : "Trình soạn giáo án"}</span>
          </div>
          <div className="tb-right">
            <div className="tb-bell" ref={bellRef}>
              <button
                className={`tb-icon tb-bell-btn${totalUnread > 0 ? " has-unread" : ""}`}
                aria-label="Thông báo"
                title="Thông báo"
                aria-haspopup="menu"
                aria-expanded={bellOpen}
                onClick={toggleBell}
              >
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M18 8a6 6 0 1 0-12 0c0 7-3 7-3 7h18s-3 0-3-7" /><path d="M13.73 21a2 2 0 0 1-3.46 0" /></svg>
                {totalUnread > 0 && (
                  <span className="tb-bell-badge" aria-label={`${totalUnread} thông báo mới`}>
                    {totalUnread > 9 ? "9+" : totalUnread}
                  </span>
                )}
              </button>
              {bellOpen && (
                <div className="tb-bell-menu" role="menu">
                  <div className="tb-bell-head">
                    <span>Thông báo</span>
                    {totalUnread > 0 && (
                      <span className="tb-bell-head-count">{totalUnread} mới</span>
                    )}
                  </div>
                  {notifs.items.length === 0 && doneNotifs.length === 0 ? (
                    <div className="tb-bell-empty">
                      <span className="tb-bell-empty-ic" aria-hidden="true">
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"><path d="M18 8a6 6 0 1 0-12 0c0 7-3 7-3 7h18s-3 0-3-7" /><path d="M13.73 21a2 2 0 0 1-3.46 0" /></svg>
                      </span>
                      <span>Chưa có thông báo nào</span>
                      <span className="tb-bell-empty-sub">Báo sinh bài và phản hồi sẽ hiện ở đây.</span>
                    </div>
                  ) : (
                    <div className="tb-bell-list">
                      {doneNotifs.map((n) => (
                        <button
                          key={n.id}
                          type="button"
                          className="tb-bell-item tb-bell-item-done"
                          onClick={() => {
                            setBellOpen(false);
                            navigate(`/projects/${n.projectId}`);
                          }}
                        >
                          <span className="tb-bell-ic done" aria-hidden="true">
                            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6 9 17l-5-5" /></svg>
                          </span>
                          <span className="tb-bell-body">
                            <span className="tb-bell-item-top">
                              <span className="tb-bell-item-kind done">Đã sinh xong</span>
                              <span className="tb-bell-item-time">
                                {new Date(n.time).toLocaleString("vi-VN", { hour12: false })}
                              </span>
                            </span>
                            <span className="tb-bell-item-msg">{n.label}</span>
                            <span className="tb-bell-item-go">Mở bài →</span>
                          </span>
                        </button>
                      ))}
                      {notifs.items.map((n) => (
                        <button
                          key={n.id}
                          type="button"
                          className={`tb-bell-item tb-bell-item-link${n.reply_seen ? "" : " unseen"}`}
                          onClick={() => {
                            setBellOpen(false);
                            navigate("/my-messages");
                          }}
                        >
                          <span className="tb-bell-ic msg" aria-hidden="true">
                            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round"><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5Z" /></svg>
                          </span>
                          <span className="tb-bell-body">
                            <span className="tb-bell-item-top">
                              <span className="tb-bell-item-kind">
                                Phản hồi {n.kind === "feedback" ? "góp ý" : "hỗ trợ"}
                              </span>
                              {n.replied_at && (
                                <span className="tb-bell-item-time">
                                  {new Date(n.replied_at).toLocaleString("vi-VN", { hour12: false })}
                                </span>
                              )}
                            </span>
                            <span className="tb-bell-item-msg">{n.reply}</span>
                            <span className="tb-bell-item-orig">Tin của bạn: “{n.content}”</span>
                          </span>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        </header>

        <section className="app-content">{children}</section>

        <footer className="app-footer">
          <span>© {new Date().getFullYear()} EduDraft AI · Nền tảng soạn giáo án</span>
          <span className="app-footer-sync"><span className="app-footer-dot" /> Đã đồng bộ</span>
        </footer>
      </main>

      <ScrollTopButton />
      <Toast message={toast} onClose={() => setToast("")} />
    </div>
  );
}
