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
    title: "AI-Powered Lesson Drafts",
    desc: "Generate structured chemistry lesson plans in seconds, ready for you to refine.",
    icon: (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="1.6">
        <path d="M12 4 l1.6 4.4 L18 10 l-4.4 1.6 L12 16 l-1.6-4.4 L6 10 l4.4-1.6 Z" />
        <path d="M18 14 l.7 1.8 L20.5 16.5 l-1.8.7 L18 19 l-.7-1.8 L15.5 16.5 l1.8-.7 Z" />
      </svg>
    ),
  },
  {
    title: "Teacher-Approved Quality",
    desc: "Every draft stays under your control — review, edit, and approve before use.",
    icon: (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="1.6">
        <path d="M12 3 L20 6 V11 C20 16 16.5 19.5 12 21 C7.5 19.5 4 16 4 11 V6 Z" />
        <path d="M9 12 l2 2 l4 -4" />
      </svg>
    ),
  },
  {
    title: "Built for the Classroom",
    desc: "Focus on what matters most — engaging your students and their success.",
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
  const [remember, setRemember] = useState(false);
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
    setLoading(true);
    try {
      if (isRegister) {
        await register(email, password, displayName);
        setMode("login");
        setDisplayName("");
        setPassword("");
        setShowPw(false);
        setSuccess("Account created successfully. Please sign in.");
      } else {
        await login(email, password);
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
              <div className="auth-brand-tag">AI-Powered. Teacher-Approved.</div>
            </div>
          </div>

          <h1 className="auth-hero">
            Empowering
            <br />
            Teachers,
            <br />
            Inspiring Students
          </h1>
          <p className="auth-lead">
            EduDraft AI helps educators save time, create engaging content, and focus on
            what matters most—student success.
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

            <h2 className="auth-title">{isRegister ? "Create your account" : "Welcome back!"}</h2>
            <p className="auth-sub">
              {isRegister ? "Sign up to start drafting lessons." : "Sign in to continue to your account."}
            </p>

            <div className="auth-switch" role="tablist" aria-label="Auth mode">
              <button type="button" className={!isRegister ? "active" : ""} onClick={() => switchMode("login")}>
                Sign In
              </button>
              <button type="button" className={isRegister ? "active" : ""} onClick={() => switchMode("register")}>
                Sign Up
              </button>
            </div>

            <form onSubmit={handleSubmit} autoComplete={isRegister ? "off" : "on"} noValidate>
              {isRegister && (
                <>
                  <label className="auth-label" htmlFor="displayName">
                    Full name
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
                      placeholder="e.g. Ms. Mai"
                      autoComplete="off"
                    />
                  </div>
                </>
              )}
              <label className="auth-label" htmlFor="email">
                Email address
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
                  placeholder="Enter your email"
                  autoComplete="username"
                  required
                />
              </div>

              <div className="auth-row">
                <label className="auth-label" htmlFor="password" style={{ marginBottom: 0 }}>
                  Password
                </label>
                {!isRegister && (
                  <a className="auth-link" href="#" onClick={(e) => e.preventDefault()}>
                    Forgot password?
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
                  placeholder="Enter your password"
                  autoComplete={isRegister ? "new-password" : "current-password"}
                  minLength={isRegister ? 6 : undefined}
                  required
                />
                <button
                  type="button"
                  className="auth-pw-toggle"
                  onClick={() => setShowPw((v) => !v)}
                  aria-label={showPw ? "Hide password" : "Show password"}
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

              <label className="auth-remember">
                <input
                  type="checkbox"
                  checked={remember}
                  onChange={(e) => setRemember(e.target.checked)}
                />
                Remember me
              </label>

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
                    ? "Signing up…"
                    : "Signing in…"
                  : isRegister
                    ? "Sign Up"
                    : "Sign In"}
              </button>
            </form>

            <div className="auth-divider">
              <span>or continue with</span>
            </div>

            <div className="auth-social">
              <button type="button" className="auth-social-btn" onClick={(e) => e.preventDefault()}>
                <svg width="20" height="20" viewBox="0 0 48 48">
                  <path fill="#4285F4" d="M45.1 24.5c0-1.6-.1-3.1-.4-4.5H24v8.5h11.8c-.5 2.7-2 5-4.4 6.6v5.5h7.1c4.1-3.8 6.6-9.4 6.6-16.1z" />
                  <path fill="#34A853" d="M24 46c5.9 0 10.9-2 14.5-5.4l-7.1-5.5c-2 1.3-4.5 2.1-7.4 2.1-5.7 0-10.5-3.8-12.2-9H4.5v5.7C8.1 41.1 15.5 46 24 46z" />
                  <path fill="#FBBC05" d="M11.8 28.2c-.4-1.3-.7-2.7-.7-4.2s.2-2.9.7-4.2v-5.7H4.5C3 17.1 2 20.4 2 24s1 6.9 2.5 9.9l7.3-5.7z" />
                  <path fill="#EA4335" d="M24 10.8c3.2 0 6.1 1.1 8.4 3.3l6.3-6.3C34.9 4.1 29.9 2 24 2 15.5 2 8.1 6.9 4.5 14.1l7.3 5.7c1.7-5.2 6.5-9 12.2-9z" />
                </svg>
                Continue with Google
              </button>
              <button type="button" className="auth-social-btn" onClick={(e) => e.preventDefault()}>
                <svg width="18" height="18" viewBox="0 0 23 23">
                  <path fill="#F25022" d="M1 1h10v10H1z" />
                  <path fill="#7FBA00" d="M12 1h10v10H12z" />
                  <path fill="#00A4EF" d="M1 12h10v10H1z" />
                  <path fill="#FFB900" d="M12 12h10v10H12z" />
                </svg>
                Continue with Microsoft
              </button>
            </div>

            <p className="auth-signup">
              {isRegister ? "Already have an account? " : "Don't have an account? "}
              <a
                className="auth-link"
                href="#"
                onClick={(e) => {
                  e.preventDefault();
                  switchMode(isRegister ? "login" : "register");
                }}
              >
                {isRegister ? "Sign in" : "Sign up"}
              </a>
            </p>

            {!isRegister && (
              <p className="auth-demo">
                Demo account: <b>demo@edudraft.ai</b> / <b>demo123</b>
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
          We respect your privacy. Your data is secure with us.
        </div>
        <div className="auth-footer-right">
          <a href="#" onClick={(e) => e.preventDefault()}>Privacy Policy</a>
          <span className="sep">|</span>
          <a href="#" onClick={(e) => e.preventDefault()}>Terms of Service</a>
          <span className="sep">|</span>
          <a href="#" onClick={(e) => e.preventDefault()}>Contact Us</a>
        </div>
      </footer>
    </div>
  );
}
