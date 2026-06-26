import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth.jsx";

function pageTitle(path) {
  if (path === "/") return "Trang chủ";
  if (path === "/projects/new") return "Tạo giáo án mới";
  if (path.startsWith("/projects/")) return "Soạn giáo án";
  return "EduDraft AI";
}

const ic = {
  dashboard: (
    <svg viewBox="0 0 24 24"><rect x="3" y="3" width="7" height="7" /><rect x="14" y="3" width="7" height="7" /><rect x="3" y="14" width="7" height="7" /><rect x="14" y="14" width="7" height="7" /></svg>
  ),
  projects: <svg viewBox="0 0 24 24"><path d="M3 7h6l2 2h10v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z" /></svg>,
  settings: <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06A1.65 1.65 0 0 0 15 19.4a1.65 1.65 0 0 0-1 .6 1.65 1.65 0 0 0-.33 1.1V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.6 15a1.65 1.65 0 0 0-.6-1 1.65 1.65 0 0 0-1.1-.33H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.6a1.65 1.65 0 0 0 1-.6A1.65 1.65 0 0 0 10.33 3V3a2 2 0 1 1 4 0v.09A1.65 1.65 0 0 0 15 4.6a1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9c.36.16.67.37 1 .6.31.23.7.33 1.1.33H21a2 2 0 1 1 0 4h-.09A1.65 1.65 0 0 0 19.4 15Z" /></svg>,
  logout: <svg viewBox="0 0 24 24"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" /><path d="m16 17 5-5-5-5" /><path d="M21 12H9" /></svg>,
  profile: <svg viewBox="0 0 24 24"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" /><circle cx="12" cy="7" r="4" /></svg>,
};

// label, icon, route (real) or null (static decoration)
const NAV_ITEMS = [
  { label: "Trang chủ", icon: ic.dashboard, to: "/" },
  { label: "Giáo án", icon: ic.projects, to: null },
];

export default function Shell({ children }) {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const accountRef = useRef(null);

  async function handleLogout() {
    setMenuOpen(false);
    await logout();
    navigate("/login");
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
    <div className={`app-shell${open ? " sb-open" : ""}`}>
      <aside className="sb">
        <Link to="/" className="sb-brand" aria-label="EduDraft AI — home">
          <span className="sb-brand-mark" aria-hidden="true">
            <svg viewBox="0 0 48 48" width="38" height="38" fill="none">
              <path d="M24 4 4 14l20 10 20-10L24 4Z" fill="#fff" />
              <path d="M10 20v10l14 7 14-7V20L24 27 10 20Z" fill="#dbeafe" />
            </svg>
          </span>
          <span className="sb-brand-name">EduDraft <small>AI</small></span>
        </Link>

        <nav className="sb-nav" aria-label="Primary">
          {NAV_ITEMS.map((item) => {
            const active = item.to && item.to === pathname;
            if (item.to) {
              return (
                <Link key={item.label} to={item.to} className={`sb-link${active ? " active" : ""}`}>
                  {item.icon}
                  <span>{item.label}</span>
                </Link>
              );
            }
            return (
              <a key={item.label} href="#" className="sb-link" onClick={(e) => e.preventDefault()}>
                {item.icon}
                <span>{item.label}</span>
              </a>
            );
          })}
        </nav>

        <button type="button" className="sb-link sb-logout" onClick={handleLogout}>
          {ic.logout}
          <span>Đăng xuất</span>
        </button>
      </aside>

      {open && <div className="sb-backdrop" onClick={() => setOpen(false)} aria-hidden="true" />}

      <main className="app-main">
        <header className="app-topbar">
          <div className="tb-left">
            <button className="tb-hamburger" aria-label="Toggle menu" onClick={() => setOpen((v) => !v)}>
              <span /><span /><span />
            </button>
            <div className="tb-title">{pageTitle(pathname)}</div>
          </div>
          <div className="tb-right">
            <button className="tb-icon" aria-label="Notifications" onClick={(e) => e.preventDefault()}>
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M18 8a6 6 0 1 0-12 0c0 7-3 7-3 7h18s-3 0-3-7" /><path d="M13.73 21a2 2 0 0 1-3.46 0" /></svg>
            </button>
            <div className="tb-account" ref={accountRef}>
              <button
                type="button"
                className="tb-user"
                onClick={() => setMenuOpen((v) => !v)}
                aria-haspopup="menu"
                aria-expanded={menuOpen}
                title="Tài khoản"
              >
                <span className="tb-avatar" aria-hidden="true" />
                <span className="tb-user-info">
                  <strong>{user?.display_name || "Teacher"}</strong>
                  <span>{user?.email || ""}</span>
                </span>
                <span className={`tb-chevron${menuOpen ? " open" : ""}`} aria-hidden="true" />
              </button>

              {menuOpen && (
                <div className="tb-menu" role="menu">
                  <div className="tb-menu-head">
                    <strong>{user?.display_name || "Teacher"}</strong>
                    <span>{user?.email || ""}</span>
                  </div>
                  <button type="button" className="tb-menu-item" role="menuitem" onClick={() => setMenuOpen(false)}>
                    {ic.profile}
                    <span>Hồ sơ</span>
                  </button>
                  <button type="button" className="tb-menu-item" role="menuitem" onClick={() => setMenuOpen(false)}>
                    {ic.settings}
                    <span>Cài đặt</span>
                  </button>
                  <div className="tb-menu-sep" />
                  <button type="button" className="tb-menu-item danger" role="menuitem" onClick={handleLogout}>
                    {ic.logout}
                    <span>Đăng xuất</span>
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <section className="app-content">{children}</section>
      </main>
    </div>
  );
}
