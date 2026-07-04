import { useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useAuth, isAnyAdmin } from "../auth.jsx";
import { api } from "../api.js";

// Đích sau khi đăng nhập: admin -> bảng điều hành, còn lại -> khu làm việc.
// KHÔNG điều hướng về "/" vì trang gốc luôn là Landing.
const workspacePath = (u) => (isAnyAdmin(u) ? "/admin/dashboard" : "/app");

// Bật nút "Đăng nhập với Google" khi có Client ID (đặt VITE_GOOGLE_CLIENT_ID ở frontend/.env).
const GOOGLE_CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID || "";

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
  const { user, login, loginWithGoogle, demoLogin, register } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const googleBtnRef = useRef(null);
  // Mở sẵn tab Đăng ký khi tới từ CTA "Tạo giáo án miễn phí" ở Landing (/login?mode=register).
  const [mode, setMode] = useState(
    searchParams.get("mode") === "register" ? "register" : "login",
  );
  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [loading, setLoading] = useState(false);
  const [demoBusy, setDemoBusy] = useState(""); // "user" | "admin" khi đang tạo acc dùng thử
  const [registered, setRegistered] = useState(false); // đã đăng ký xong -> hiện box + đếm ngược
  const [countdown, setCountdown] = useState(5);
  // Modal "Quên mật khẩu": tự đặt lại mật khẩu ngay (không xác minh danh tính).
  const [forgotOpen, setForgotOpen] = useState(false);
  const [forgotEmail, setForgotEmail] = useState("");
  const [forgotPw, setForgotPw] = useState("");
  const [forgotPw2, setForgotPw2] = useState("");
  const [forgotShowPw, setForgotShowPw] = useState(false);
  const [forgotBusy, setForgotBusy] = useState(false);
  const [forgotErr, setForgotErr] = useState("");
  const [forgotDone, setForgotDone] = useState(false);
  const isRegister = mode === "register";

  // Sau khi đăng ký: đếm ngược 5s rồi chuyển đến trang chủ (dashboard).
  useEffect(() => {
    if (!registered) return undefined;
    if (countdown <= 0) {
      navigate(workspacePath(user));
      return undefined;
    }
    const t = setTimeout(() => setCountdown((c) => c - 1), 1000);
    return () => clearTimeout(t);
  }, [registered, countdown, navigate, user]);

  // Nút "dùng thử nhanh": backend tự tạo acc (user / admin phụ chỉ xem) rồi đăng nhập luôn.
  async function handleDemo(kind) {
    if (demoBusy) return;
    setError("");
    setSuccess("");
    setDemoBusy(kind);
    try {
      const loggedIn = await demoLogin(kind);
      navigate(workspacePath(loggedIn));
    } catch (err) {
      setError(err.message || "Không tạo được tài khoản dùng thử. Vui lòng thử lại.");
    } finally {
      setDemoBusy("");
    }
  }

  // Mở modal quên mật khẩu, lấy sẵn email đang gõ ở ô đăng nhập cho tiện.
  function openForgot() {
    setForgotEmail(email.trim());
    setForgotPw("");
    setForgotPw2("");
    setForgotShowPw(false);
    setForgotErr("");
    setForgotDone(false);
    setForgotOpen(true);
  }

  async function handleForgotSubmit(e) {
    e.preventDefault();
    setForgotErr("");
    const trimmed = forgotEmail.trim();
    if (!trimmed || !trimmed.includes("@")) {
      setForgotErr("Vui lòng nhập địa chỉ email hợp lệ.");
      return;
    }
    if (forgotPw.length < 8) {
      setForgotErr("Mật khẩu mới phải có ít nhất 8 ký tự.");
      return;
    }
    if (forgotPw !== forgotPw2) {
      setForgotErr("Mật khẩu xác nhận không khớp.");
      return;
    }
    setForgotBusy(true);
    try {
      await api.resetPassword(trimmed, forgotPw);
      setForgotDone(true);
      setEmail(trimmed); // điền sẵn email vào ô đăng nhập để user đăng nhập lại ngay
    } catch (err) {
      setForgotErr(err.message || "Không đặt lại được mật khẩu. Vui lòng thử lại.");
    } finally {
      setForgotBusy(false);
    }
  }

  function switchMode(nextMode) {
    setMode(nextMode);
    setError("");
    setSuccess("");
    setDisplayName("");
    setEmail("");
    setPassword("");
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSuccess("");

    const trimmedEmail = email.trim();
    if (isRegister && displayName.trim().length <= 3) {
      setError("Họ và tên phải nhiều hơn 3 ký tự.");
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
    if (isRegister && password.length < 8) {
      setError("Mật khẩu phải có ít nhất 8 ký tự.");
      return;
    }

    setLoading(true);
    try {
      if (isRegister) {
        await register(trimmedEmail, password, displayName.trim());
        setRegistered(true); // hiện box thành công, đếm ngược 5s rồi vào dashboard
      } else {
        const loggedIn = await login(trimmedEmail, password);
        navigate(workspacePath(loggedIn));
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  // Nạp Google Identity Services + render nút chính chủ (dùng cho cả đăng nhập & đăng ký).
  useEffect(() => {
    if (!GOOGLE_CLIENT_ID) return undefined;
    let cancelled = false;
    function renderBtn() {
      const g = window.google;
      if (cancelled || !g?.accounts?.id || !googleBtnRef.current) return;
      g.accounts.id.initialize({
        client_id: GOOGLE_CLIENT_ID,
        callback: async (resp) => {
          try {
            const loggedIn = await loginWithGoogle(resp.credential);
            navigate(workspacePath(loggedIn));
          } catch (err) {
            setError(err.message || "Đăng nhập Google không thành công.");
          }
        },
      });
      googleBtnRef.current.innerHTML = "";
      g.accounts.id.renderButton(googleBtnRef.current, {
        theme: "outline",
        size: "large",
        text: "continue_with",
        shape: "pill",
        width: 330,
        locale: "vi",
      });
    }
    // GSI sẵn sàng -> render ngay. Nếu chưa (KỂ CẢ khi thẻ <script> đã thêm ở lần mount
    // trước nhưng chưa tải xong) -> gắn listener 'load' để render khi xong. Trước đây nhánh
    // "existing" chỉ gọi renderBtn() một lần: nếu script chưa kịp tải là nút KẸT ẨN
    // (lúc ẩn lúc hiện tùy mạng / lúc đổi qua tab Đăng ký).
    let script = document.getElementById("google-gsi");
    if (window.google?.accounts?.id) {
      renderBtn();
    } else {
      if (!script) {
        script = document.createElement("script");
        script.src = "https://accounts.google.com/gsi/client";
        script.async = true;
        script.defer = true;
        script.id = "google-gsi";
        document.head.appendChild(script);
      }
      script.addEventListener("load", renderBtn);
    }
    return () => {
      cancelled = true;
      script?.removeEventListener("load", renderBtn);
    };
    // Render 1 lần cho cả đăng nhập & đăng ký — KHÔNG phụ thuộc isRegister để nút khỏi bị
    // xóa/vẽ lại (chớp tắt) mỗi lần chuyển tab.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="auth-page">
      <div className="auth-split">
        {/* LEFT — hero / branding */}
        <section className="auth-left">
          <div className="auth-left-card">
          <div className="auth-brand">
            <img src="/edudraft_icon.png" alt="" className="auth-brand-logo" />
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
          </div>
        </section>

        {/* RIGHT — sign-in card */}
        <section className="auth-right">
          <div className="auth-card2">
            <div className="auth-card-brand">
              <img src="/edudraft_logo.png" alt="EduDraft AI" className="auth-card-logo" />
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
                      placeholder="Nguyễn Văn A"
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
                  <a
                    className="auth-link"
                    href="#"
                    onClick={(e) => {
                      e.preventDefault();
                      openForgot();
                    }}
                  >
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
                  minLength={isRegister ? 8 : undefined}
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

            {GOOGLE_CLIENT_ID && (
              <>
                <div className="auth-divider"><span>hoặc</span></div>
                <div className="auth-google" ref={googleBtnRef} />
              </>
            )}

            {!isRegister && (
              <div className="auth-quick">
                <div className="auth-quick-head">
                  <span>Dùng thử nhanh</span>
                  <small>tự tạo tài khoản, không cần đăng ký</small>
                </div>
                <div className="auth-quick-btns">
                  <button
                    type="button"
                    className="auth-quick-btn"
                    disabled={!!demoBusy}
                    onClick={() => handleDemo("user")}
                  >
                    <span className="auth-quick-ic" aria-hidden="true">
                      <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                        <circle cx="12" cy="8" r="3.5" />
                        <path d="M5 20 c0-3.5 3-5.5 7-5.5 s7 2 7 5.5" />
                      </svg>
                    </span>
                    <span className="auth-quick-txt">
                      <strong>{demoBusy === "user" ? "Đang tạo tài khoản…" : "Truy cập với tư cách User"}</strong>
                      <small>Không gian soạn giáo án riêng để trải nghiệm</small>
                    </span>
                  </button>
                  <button
                    type="button"
                    className="auth-quick-btn"
                    disabled={!!demoBusy}
                    onClick={() => handleDemo("admin")}
                  >
                    <span className="auth-quick-ic" aria-hidden="true">
                      <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                        <path d="M12 3 L20 6 V11 C20 16 16.5 19.5 12 21 C7.5 19.5 4 16 4 11 V6 Z" />
                        <path d="M9 12 l2 2 l4 -4" />
                      </svg>
                    </span>
                    <span className="auth-quick-txt">
                      <strong>{demoBusy === "admin" ? "Đang tạo tài khoản…" : "Truy cập với tư cách Admin"}</strong>
                      <small>Xem bảng điều hành quản trị (chế độ chỉ xem)</small>
                    </span>
                  </button>
                </div>
              </div>
            )}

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

      {forgotOpen && (
        <div
          className="auth-success-overlay"
          role="dialog"
          aria-modal="true"
          aria-label="Quên mật khẩu"
          onClick={(e) => {
            if (e.target === e.currentTarget && !forgotBusy) setForgotOpen(false);
          }}
        >
          <div className="auth-success-box">
            {forgotDone ? (
              <>
                <div className="auth-success-ic">
                  <svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round">
                    <path d="m5 12 4 4L19 7" />
                  </svg>
                </div>
                <h3 className="auth-success-title">Đã đặt lại mật khẩu!</h3>
                <p className="auth-success-sub">
                  Mật khẩu mới đã được cập nhật. Bạn có thể đăng nhập ngay bằng mật khẩu vừa đặt.
                </p>
                <button
                  type="button"
                  className="auth-submit"
                  onClick={() => setForgotOpen(false)}
                >
                  Đăng nhập
                </button>
              </>
            ) : (
              <form onSubmit={handleForgotSubmit} noValidate>
                <h3 className="auth-success-title">Đặt lại mật khẩu</h3>
                <p className="auth-success-sub">
                  Nhập email tài khoản và mật khẩu mới của bạn.
                </p>
                <label className="auth-label" htmlFor="forgotEmail">
                  Địa chỉ email
                </label>
                <div className="auth-field">
                  <svg className="auth-field-ic" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                    <rect x="2.5" y="4.5" width="19" height="15" rx="2.5" />
                    <path d="M3 6 L12 13 L21 6" />
                  </svg>
                  <input
                    id="forgotEmail"
                    type="email"
                    value={forgotEmail}
                    onChange={(e) => setForgotEmail(e.target.value)}
                    placeholder="Nhập email của bạn"
                    autoComplete="username"
                    spellCheck={false}
                    autoCorrect="off"
                    autoCapitalize="none"
                    required
                  />
                </div>
                <label className="auth-label" htmlFor="forgotPw">
                  Mật khẩu mới
                </label>
                <div className="auth-field">
                  <svg className="auth-field-ic" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                    <rect x="4.5" y="10.5" width="15" height="10" rx="2.5" />
                    <path d="M8 10.5 V7.5 a4 4 0 0 1 8 0 V10.5" />
                  </svg>
                  <input
                    id="forgotPw"
                    type={forgotShowPw ? "text" : "password"}
                    value={forgotPw}
                    onChange={(e) => setForgotPw(e.target.value)}
                    placeholder="Ít nhất 8 ký tự"
                    autoComplete="new-password"
                    minLength={8}
                    required
                  />
                  <button
                    type="button"
                    className="auth-pw-toggle"
                    onClick={() => setForgotShowPw((v) => !v)}
                    aria-label={forgotShowPw ? "Ẩn mật khẩu" : "Hiện mật khẩu"}
                  >
                    {forgotShowPw ? (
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
                <label className="auth-label" htmlFor="forgotPw2">
                  Xác nhận mật khẩu mới
                </label>
                <div className="auth-field">
                  <svg className="auth-field-ic" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                    <rect x="4.5" y="10.5" width="15" height="10" rx="2.5" />
                    <path d="M8 10.5 V7.5 a4 4 0 0 1 8 0 V10.5" />
                  </svg>
                  <input
                    id="forgotPw2"
                    type={forgotShowPw ? "text" : "password"}
                    value={forgotPw2}
                    onChange={(e) => setForgotPw2(e.target.value)}
                    placeholder="Nhập lại mật khẩu mới"
                    autoComplete="new-password"
                    minLength={8}
                    required
                  />
                </div>
                {forgotErr && (
                  <p className="auth-error" role="alert">
                    {forgotErr}
                  </p>
                )}
                <button className="auth-submit" type="submit" disabled={forgotBusy}>
                  {forgotBusy ? "Đang đặt lại…" : "Đặt lại mật khẩu"}
                </button>
                <button
                  type="button"
                  className="auth-link"
                  style={{ display: "block", margin: "12px auto 0", background: "none", border: "none", cursor: "pointer" }}
                  onClick={() => !forgotBusy && setForgotOpen(false)}
                >
                  Huỷ
                </button>
              </form>
            )}
          </div>
        </div>
      )}

      {registered && (
        <div className="auth-success-overlay" role="status" aria-live="polite">
          <div className="auth-success-box">
            <div className="auth-success-ic">
              <svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round">
                <path d="m5 12 4 4L19 7" />
              </svg>
            </div>
            <h3 className="auth-success-title">Đăng ký thành công!</h3>
            <p className="auth-success-sub">
              Chào mừng bạn đến với EduDraft AI. Đang chuyển đến trang chủ trong{" "}
              <b>{countdown}s</b>…
            </p>
            <div className="auth-success-bar">
              <span style={{ width: `${((5 - countdown) / 5) * 100}%` }} />
            </div>
            <button type="button" className="auth-submit" onClick={() => navigate(workspacePath(user))}>
              Vào ngay
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
