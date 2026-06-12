import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../auth.jsx";
import Icon from "./Icon.jsx";

export default function Nav() {
  const { token, user, logout } = useAuth();
  const navigate = useNavigate();

  async function handleLogout() {
    await logout();
    navigate("/login");
  }

  return (
    <header className="nav">
      <Link to="/" className="brand" aria-label="EduDraft AI — trang chủ">
        <Icon name="beaker" />
        EduDraft <span>AI</span>
      </Link>
      <nav className="nav-links">
        {token ? (
          <>
            <Link to="/" className="btn btn-sm btn-ghost">
              <Icon name="dashboard" /> Dashboard
            </Link>
            <Link to="/projects/new" className="btn btn-sm btn-primary">
              <Icon name="plus" /> Bài mới
            </Link>
            <span className="nav-user">{user?.display_name || user?.email}</span>
            <button className="btn btn-sm btn-ghost" onClick={handleLogout} aria-label="Đăng xuất">
              <Icon name="logout" /> Đăng xuất
            </button>
          </>
        ) : (
          <Link to="/login" className="btn btn-sm">
            <Icon name="login" /> Đăng nhập
          </Link>
        )}
      </nav>
    </header>
  );
}
