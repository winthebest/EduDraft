import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../auth.jsx";
import Icon from "../components/Icon.jsx";

export default function Login() {
  const { login, register } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState("login");
  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("demo@edudraft.ai");
  const [password, setPassword] = useState("demo123");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const isRegister = mode === "register";

  function switchMode(nextMode) {
    setMode(nextMode);
    setError("");
    setDisplayName("");
    setEmail(nextMode === "login" ? "demo@edudraft.ai" : "");
    setPassword(nextMode === "login" ? "demo123" : "");
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      if (isRegister) {
        await register(email, password, displayName);
      } else {
        await login(email, password);
      }
      navigate("/");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="auth-wrap">
      <div className="card auth-card">
        <span className="auth-logo">
          <Icon name="beaker" />
        </span>
        <h1>{isRegister ? "Đăng ký EduDraft AI" : "Đăng nhập EduDraft AI"}</h1>
        <p className="muted">Trợ lý soạn nháp giáo án Hóa học THCS.</p>
        <div className="auth-switch" role="tablist" aria-label="Chọn chế độ xác thực">
          <button
            type="button"
            className={!isRegister ? "active" : ""}
            onClick={() => switchMode("login")}
          >
            Đăng nhập
          </button>
          <button
            type="button"
            className={isRegister ? "active" : ""}
            onClick={() => switchMode("register")}
          >
            Đăng ký
          </button>
        </div>
        <form onSubmit={handleSubmit} noValidate>
          {isRegister && (
            <>
              <label htmlFor="displayName">Tên hiển thị</label>
              <input
                id="displayName"
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                type="text"
                autoComplete="name"
                placeholder="VD: Cô Mai"
              />
            </>
          )}
          <label htmlFor="email">Email</label>
          <input
            id="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            type="email"
            autoComplete="username"
            required
          />
          <label htmlFor="password">Mật khẩu</label>
          <input
            id="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            type="password"
            autoComplete={isRegister ? "new-password" : "current-password"}
            minLength={isRegister ? 6 : undefined}
            required
          />
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          <button className="btn btn-primary block" disabled={loading} style={{ marginTop: "1rem" }}>
            {loading ? <Icon name="clock" className="spin" /> : <Icon name="login" />}
            {loading
              ? isRegister
                ? "Đang đăng ký…"
                : "Đang đăng nhập…"
              : isRegister
                ? "Đăng ký"
                : "Đăng nhập"}
          </button>
        </form>
        {!isRegister && (
          <p className="demo-hint small muted">
            Tài khoản demo: <b>demo@edudraft.ai</b> / <b>demo123</b>
          </p>
        )}
      </div>
    </div>
  );
}
