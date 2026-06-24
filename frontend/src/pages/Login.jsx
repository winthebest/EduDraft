import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../auth.jsx";

const CapIcon = ({ size = 24, color = "#fff" }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth="1.4">
    <path d="M12 3 L22 8 L12 13 L2 8 Z" fill={`${color}1f`} />
    <path d="M5 9.5 V14 C5 14 8 16 12 16 C16 16 19 14 19 14 V9.5" />
    <line x1="22" y1="8" x2="22" y2="13" />
    <circle cx="8.5" cy="9.5" r="0.9" fill={color} stroke="none" />
    <circle cx="15.5" cy="9.5" r="0.9" fill={color} stroke="none" />
  </svg>
);

const features = [
  {
    title: "Soạn bài bằng AI",
    desc: "Tạo giáo án Hóa học có cấu trúc chỉ trong vài giây, sẵn sàng để bạn tinh chỉnh.",
    icon: (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="1.6">
        <path d="M12 4 l1.6 4.4 L18 10 l-4.4 1.6 L12 16 l-1.6-4.4 L6 10 l4.4-1.6 Z" />
        <path d="M18 14 l.7 1.8 L20.5 16.5 l-1.8.7 L18 19 l-.7-1.8 L15.5 16.5 l1.8-.7 Z" />
      </svg>
    ),
  },
  {
    title: "Chất lượng do giáo viên kiểm duyệt",
    desc: "Mọi bản nháp đều nằm trong tầm kiểm soát của bạn — xem lại, chỉnh sửa và duyệt trước khi dùng.",
    icon: (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="1.6">
        <path d="M12 3 L20 6 V11 C20 16 16.5 19.5 12 21 C7.5 19.5 4 16 4 11 V6 Z" />
        <path d="M9 12 l2 2 l4 -4" />
      </svg>
    ),
  },
  {
    title: "Thiết kế cho lớp học",
    desc: "Tập trung vào điều quan trọng nhất — truyền cảm hứng cho học sinh và sự thành công của các em.",
    icon: (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="1.6">
        <circle cx="9" cy="8" r="3" />
        <path d="M3.5 19 C3.5 15.5 6 14 9 14 C12 14 14.5 15.5 14.5 19" />
        <path d="M16 6.5 a2.5 2.5 0 0 1 0 5" />
        <path d="M17 14.2 C19 14.8 20.5 16.2 20.5 19" />
      </svg>
    ),
  },
];

export default function Login() {
  const { login, register } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState("login");
  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("demo@edudraft.ai");
  const [password, setPassword] = useState("demo123");
  const [showPw, setShowPw] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [loading, setLoading] = useState(false);
  const isRegister = mode === "register";

  function switchMode(nextMode) {
    setMode(nextMode);
    setError("");
    setSuccess("");
    setDisplayName("");
    setEmail(nextMode === "login" ? "demo@edudraft.ai" : "");
    setPassword(nextMode === "login" ? "demo123" : "");
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSuccess("");

    const trimmedEmail = email.trim();
    if (isRegister && !displayName.trim()) {
      setError("Vui lòng nhập họ và tên.");
      return;
    }
    if (!trimmedEmail) {
      setError("Vui lòng nhập địa chỉ email.");
      return;
    }
    if (!password) {
      setError("Vui lòng nhập mật khẩu.");
      return;
    }
    if (isRegister && password.length < 6) {
      setError("Mật khẩu phải có ít nhất 6 ký tự.");
      return;
    }

    setLoading(true);
    try {
      if (isRegister) {
        await register(trimmedEmail, password, displayName.trim());
        setMode("login");
        setDisplayName("");
        setPassword("");
        setShowPw(false);
        setSuccess("Tạo tài khoản thành công. Vui lòng đăng nhập.");
      } else {
        await login(trimmedEmail, password);
        navigate("/");
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="auth-page">
      <div className="auth-split">
        {/* LEFT — hero / branding */}
        <section className="auth-left">
          <div className="auth-brand">
            <CapIcon size={46} />
            <div>
              <div className="auth-brand-name">EduDraft AI</div>
              <div className="auth-brand-tag">Hỗ trợ bởi AI. Giáo viên kiểm duyệt.</div>
            </div>
          </div>

          <h1 className="auth-hero">
            Tiếp sức Giáo viên
            <br />
          </h1>
          <p className="auth-lead">
            EduDraft AI giúp giáo viên tiết kiệm thời gian, tạo nội dung hấp dẫn và tập trung
            vào điều quan trọng nhất — sự thành công của học sinh.
          </p>

          <div className="auth-features">
            {features.map((f) => (
              <div className="auth-feature" key={f.title}>
                <div className="auth-feature-ic">{f.icon}</div>
                <div>
                  <div className="auth-feature-t">{f.title}</div>
                  <div className="auth-feature-d">{f.desc}</div>
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* RIGHT — sign-in card */}
        <section className="auth-right">
          <div className="auth-card2">
            <div className="auth-card-brand">
              <CapIcon size={42} color="#143a8f" />
              <div className="auth-card-brand-name">EduDraft AI</div>
            </div>

            <h2 className="auth-title">{isRegister ? "Tạo tài khoản" : "Chào mừng trở lại!"}</h2>
            <p className="auth-sub">
              {isRegister ? "Đăng ký để bắt đầu soạn bài." : "Đăng nhập để tiếp tục với tài khoản của bạn."}
            </p>

            <div className="auth-switch" role="tablist" aria-label="Chế độ đăng nhập">
              <button type="button" className={!isRegister ? "active" : ""} onClick={() => switchMode("login")}>
                Đăng nhập
              </button>
              <button type="button" className={isRegister ? "active" : ""} onClick={() => switchMode("register")}>
                Đăng ký
              </button>
            </div>

            <form onSubmit={handleSubmit} autoComplete={isRegister ? "off" : "on"} noValidate>
              {isRegister && (
                <>
                  <label className="auth-label" htmlFor="displayName">
                    Họ và tên
                  </label>
                  <div className="auth-field">
                    <svg className="auth-field-ic" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                      <circle cx="12" cy="8" r="3.5" />
                      <path d="M5 20 c0-3.5 3-5.5 7-5.5 s7 2 7 5.5" />
                    </svg>
                    <input
                      id="displayName"
                      name="edudraftDisplayName"
                      type="text"
                      value={displayName}
                      onChange={(e) => setDisplayName(e.target.value)}
                      placeholder="VD: Cô Mai"
                      autoComplete="off"
                      spellCheck={false}
                    />
                  </div>
                </>
              )}
              <label className="auth-label" htmlFor="email">
                Địa chỉ email
              </label>
              <div className="auth-field">
                <svg className="auth-field-ic" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                  <rect x="2.5" y="4.5" width="19" height="15" rx="2.5" />
                  <path d="M3 6 L12 13 L21 6" />
                </svg>
                <input
                  id="email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="Nhập email của bạn"
                  autoComplete="username"
                  spellCheck={false}
                  autoCorrect="off"
                  autoCapitalize="none"
                  required
                />
              </div>

              <div className="auth-row">
                <label className="auth-label" htmlFor="password" style={{ marginBottom: 0 }}>
                  Mật khẩu
                </label>
                {!isRegister && (
                  <a className="auth-link" href="#" onClick={(e) => e.preventDefault()}>
                    Quên mật khẩu?
                  </a>
                )}
              </div>
              <div className="auth-field">
                <svg className="auth-field-ic" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                  <rect x="4.5" y="10.5" width="15" height="10" rx="2.5" />
                  <path d="M8 10.5 V7.5 a4 4 0 0 1 8 0 V10.5" />
                </svg>
                <input
                  id="password"
                  type={showPw ? "text" : "password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Nhập mật khẩu của bạn"
                  autoComplete={isRegister ? "new-password" : "current-password"}
                  minLength={isRegister ? 6 : undefined}
                  required
                />
                <button
                  type="button"
                  className="auth-pw-toggle"
                  onClick={() => setShowPw((v) => !v)}
                  aria-label={showPw ? "Ẩn mật khẩu" : "Hiện mật khẩu"}
                >
                  {showPw ? (
                    <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                      <path d="M2 12 C4 7 8 4.5 12 4.5 C16 4.5 20 7 22 12 C20 17 16 19.5 12 19.5 C8 19.5 4 17 2 12 Z" />
                      <circle cx="12" cy="12" r="3" />
                      <line x1="4" y1="4" x2="20" y2="20" />
                    </svg>
                  ) : (
                    <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                      <path d="M2 12 C4 7 8 4.5 12 4.5 C16 4.5 20 7 22 12 C20 17 16 19.5 12 19.5 C8 19.5 4 17 2 12 Z" />
                      <circle cx="12" cy="12" r="3" />
                    </svg>
                  )}
                </button>
              </div>

              {error && (
                <p className="auth-error" role="alert">
                  {error}
                </p>
              )}
              {success && (
                <p
                  className="auth-error"
                  role="status"
                  style={{ color: "#047857" }}
                >
                  {success}
                </p>
              )}

              <button className="auth-submit" type="submit" disabled={loading}>
                {loading
                  ? isRegister
                    ? "Đang đăng ký…"
                    : "Đang đăng nhập…"
                  : isRegister
                    ? "Đăng ký"
                    : "Đăng nhập"}
              </button>
            </form>

            <p className="auth-signup">
              {isRegister ? "Đã có tài khoản? " : "Chưa có tài khoản? "}
              <a
                className="auth-link"
                href="#"
                onClick={(e) => {
                  e.preventDefault();
                  switchMode(isRegister ? "login" : "register");
                }}
              >
                {isRegister ? "Đăng nhập" : "Đăng ký"}
              </a>
            </p>

            {!isRegister && (
              <p className="auth-demo">
                Tài khoản dùng thử: <b>demo@edudraft.ai</b> / <b>demo123</b>
              </p>
            )}
          </div>
        </section>
      </div>

      {/* FOOTER */}
      <footer className="auth-footer">
        <div className="auth-footer-left">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="rgba(255,255,255,0.8)" strokeWidth="1.7">
            <path d="M12 3 L20 6 V11 C20 16 16.5 19.5 12 21 C7.5 19.5 4 16 4 11 V6 Z" />
            <path d="M9 12 l2 2 l4 -4" />
          </svg>
          Chúng tôi tôn trọng quyền riêng tư của bạn. Dữ liệu của bạn được bảo mật an toàn.
        </div>
        <div className="auth-footer-right">
          <a href="#" onClick={(e) => e.preventDefault()}>Chính sách bảo mật</a>
          <span className="sep">|</span>
          <a href="#" onClick={(e) => e.preventDefault()}>Điều khoản dịch vụ</a>
          <span className="sep">|</span>
          <a href="#" onClick={(e) => e.preventDefault()}>Liên hệ</a>
        </div>
      </footer>
    </div>
  );
}
