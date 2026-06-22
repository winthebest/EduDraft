import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth.jsx";

function pageTitle(path) {
  if (path === "/") return "Dashboard";
  if (path === "/projects/new") return "New Project";
  if (path.startsWith("/projects/")) return "Lesson Editor";
  return "EduDraft AI";
}

const ic = {
  dashboard: (
    <svg viewBox="0 0 24 24"><rect x="3" y="3" width="7" height="7" /><rect x="14" y="3" width="7" height="7" /><rect x="3" y="14" width="7" height="7" /><rect x="14" y="14" width="7" height="7" /></svg>
  ),
  projects: <svg viewBox="0 0 24 24"><path d="M3 7h6l2 2h10v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z" /></svg>,
  templates: <svg viewBox="0 0 24 24"><path d="M6 2h9l5 5v15H6Z" /><path d="M14 2v6h6" /><path d="M9 13h6" /><path d="M9 17h5" /></svg>,
  ai: <svg viewBox="0 0 24 24"><path d="m12 3 1.8 5.1L19 10l-5.2 1.9L12 17l-1.8-5.1L5 10l5.2-1.9L12 3Z" /><path d="M5 16v3" /><path d="M3.5 17.5h3" /><path d="M19 4v3" /><path d="M17.5 5.5h3" /></svg>,
  documents: <svg viewBox="0 0 24 24"><path d="M6 2h9l5 5v15H6Z" /><path d="M14 2v6h6" /><path d="M9 13h6" /><path d="M9 17h6" /></svg>,
  analytics: <svg viewBox="0 0 24 24"><path d="M4 19V9" /><path d="M10 19V5" /><path d="M16 19v-8" /><path d="M22 19V3" /><path d="M2 19h22" /></svg>,
  team: <svg viewBox="0 0 24 24"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" /><circle cx="9" cy="7" r="4" /><path d="M23 21v-2a4 4 0 0 0-3-3.87" /><path d="M16 3.13a4 4 0 0 1 0 7.75" /></svg>,
  settings: <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06A1.65 1.65 0 0 0 15 19.4a1.65 1.65 0 0 0-1 .6 1.65 1.65 0 0 0-.33 1.1V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.6 15a1.65 1.65 0 0 0-.6-1 1.65 1.65 0 0 0-1.1-.33H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.6a1.65 1.65 0 0 0 1-.6A1.65 1.65 0 0 0 10.33 3V3a2 2 0 1 1 4 0v.09A1.65 1.65 0 0 0 15 4.6a1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9c.36.16.67.37 1 .6.31.23.7.33 1.1.33H21a2 2 0 1 1 0 4h-.09A1.65 1.65 0 0 0 19.4 15Z" /></svg>,
  help: <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" /><path d="M9.09 9a3 3 0 1 1 5.83 1c-.7 1.05-1.92 1.43-2.52 2.5" /><path d="M12 17h.01" /></svg>,
  logout: <svg viewBox="0 0 24 24"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" /><path d="m16 17 5-5-5-5" /><path d="M21 12H9" /></svg>,
  profile: <svg viewBox="0 0 24 24"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" /><circle cx="12" cy="7" r="4" /></svg>,
};

// label, icon, route (real) or null (static decoration)
const NAV_ITEMS = [
  { label: "Dashboard", icon: ic.dashboard, to: "/" },
  { label: "Projects", icon: ic.projects, to: null },
  { label: "Templates", icon: ic.templates, to: null },
  { label: "AI Assistant", icon: ic.ai, to: null },
  { label: "Documents", icon: ic.documents, to: null },
  { label: "Analytics", icon: ic.analytics, to: null },
  { label: "Team", icon: ic.team, to: null },
  { label: "Settings", icon: ic.settings, to: null },
  { label: "Help & Support", icon: ic.help, to: null },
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
          <span className="sb-brand-name">eduDraft <small>AI</small></span>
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
          <button type="button" className="sb-link sb-logout" onClick={handleLogout}>
            {ic.logout}
            <span>Log out</span>
          </button>
        </nav>

        <div className="sb-upgrade">
          <div className="sb-upgrade-title">
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="m3 17 2-9 5 5 4-8 5 8 2-5v9Z" /><path d="M3 21h18" /></svg>
            Upgrade to Pro
          </div>
          <p>Unlock advanced features, more templates, and priority support.</p>
          <button type="button" onClick={(e) => e.preventDefault()}>Upgrade Now</button>
        </div>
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
