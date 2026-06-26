import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import Icon from "../components/Icon.jsx";
import Toast from "../components/Toast.jsx";

const TABS = [
  { key: "profile", label: "Hồ sơ" },
  { key: "preferences", label: "Tùy chọn" },
  { key: "subscription", label: "Gói dịch vụ" },
];

// Tùy chọn lưu cục bộ (trình duyệt) — dùng để điền sẵn form Tạo bài học. LessonForm đọc key này.
export const PREFS_KEY = "c2.prefs";
const SERIES = [
  { value: "KNTT", label: "Kết nối tri thức" },
  { value: "CTST", label: "Chân trời sáng tạo" },
  { value: "CanhDieu", label: "Cánh diều" },
];
const GRADES = [10, 11, 12];

function readPrefs() {
  try {
    return JSON.parse(localStorage.getItem(PREFS_KEY)) || {};
  } catch {
    return {};
  }
}

export default function Settings() {
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const tab = TABS.some((t) => t.key === params.get("tab")) ? params.get("tab") : "profile";
  const setTab = (k) => setParams(k === "profile" ? {} : { tab: k });

  const [prefs, setPrefs] = useState(() => ({
    grade_level: 10,
    textbook_series: "CanhDieu",
    ...readPrefs(),
  }));
  const [toast, setToast] = useState("");

  // Đổi mật khẩu
  const [pw, setPw] = useState({ current: "", next: "", confirm: "" });
  const [pwSaving, setPwSaving] = useState(false);
  const [pwError, setPwError] = useState("");
  const setPwField = (k) => (e) => setPw((p) => ({ ...p, [k]: e.target.value }));

  async function changePassword(e) {
    e.preventDefault();
    setPwError("");
    if (pw.next.length < 6) {
      setPwError("Mật khẩu mới phải có ít nhất 6 ký tự.");
      return;
    }
    if (pw.next !== pw.confirm) {
      setPwError("Xác nhận mật khẩu không khớp.");
      return;
    }
    setPwSaving(true);
    try {
      await api.changePassword(pw.current, pw.next);
      setPw({ current: "", next: "", confirm: "" });
      setToast("Đã đổi mật khẩu thành công.");
    } catch (err) {
      setPwError(err.message || "Đổi mật khẩu không thành công.");
    } finally {
      setPwSaving(false);
    }
  }

  function savePrefs() {
    try {
      localStorage.setItem(PREFS_KEY, JSON.stringify(prefs));
      setToast("Đã lưu tùy chọn trên trình duyệt này.");
    } catch {
      setToast("Không lưu được tùy chọn (trình duyệt chặn lưu trữ).");
    }
  }

  return (
    <div className="admin-page settings-page">
      <div className="detail-head">
        <div>
          <h1>Cài đặt người dùng</h1>
          <p className="muted">Quản lý tài khoản, tùy chọn và gói dịch vụ.</p>
        </div>
      </div>

      <div className="detail-tabs" role="tablist" aria-label="Mục cài đặt">
        {TABS.map((t) => (
          <button
            key={t.key}
            type="button"
            role="tab"
            aria-selected={tab === t.key}
            className={tab === t.key ? "active" : ""}
            onClick={() => setTab(t.key)}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "profile" && (
        <>
          <div className="card settings-card">
            <div className="section-head">
              <span className="section-ic">
                <Icon name="shield" />
              </span>
              <div>
                <h3 className="section-title">Thông tin tài khoản</h3>
                <p className="section-sub">Thông tin đăng nhập của bạn (chỉ xem).</p>
              </div>
            </div>
            <div className="field">
              <label htmlFor="acc-email">Email</label>
              <input id="acc-email" value={user?.email || ""} readOnly />
            </div>
            <div className="field">
              <label htmlFor="acc-name">Họ và tên</label>
              <input id="acc-name" value={user?.display_name || "—"} readOnly />
            </div>
            <div className="field">
              <label>Vai trò</label>
              <div>
                <span className={`badge ${user?.role === "admin" ? "badge-exported" : "badge-reviewed"}`}>
                  {user?.role === "admin" ? "Quản trị viên" : "Giáo viên"}
                </span>
              </div>
            </div>
            <p className="muted small settings-note">
              <Icon name="info" /> Cần đổi tên hoặc email? Liên hệ quản trị viên qua trang Hỗ trợ.
            </p>
          </div>

          <form className="card settings-card" onSubmit={changePassword}>
            <div className="section-head">
              <span className="section-ic">
                <Icon name="shield" />
              </span>
              <div>
                <h3 className="section-title">Đổi mật khẩu</h3>
                <p className="section-sub">Đặt mật khẩu mới cho tài khoản của bạn.</p>
              </div>
            </div>
            <div className="field">
              <label htmlFor="pw-current">Mật khẩu hiện tại</label>
              <input
                id="pw-current"
                type="password"
                autoComplete="current-password"
                value={pw.current}
                onChange={setPwField("current")}
                placeholder="Nhập mật khẩu hiện tại"
              />
            </div>
            <div className="row">
              <div className="col">
                <label htmlFor="pw-next">Mật khẩu mới</label>
                <input
                  id="pw-next"
                  type="password"
                  autoComplete="new-password"
                  value={pw.next}
                  onChange={setPwField("next")}
                  placeholder="Ít nhất 6 ký tự"
                />
              </div>
              <div className="col">
                <label htmlFor="pw-confirm">Xác nhận mật khẩu mới</label>
                <input
                  id="pw-confirm"
                  type="password"
                  autoComplete="new-password"
                  value={pw.confirm}
                  onChange={setPwField("confirm")}
                  placeholder="Nhập lại mật khẩu mới"
                />
              </div>
            </div>
            {pwError && (
              <p className="banner warn-banner" role="alert">
                <Icon name="warning" /> {pwError}
              </p>
            )}
            <div className="form-actions settings-actions">
              <button
                type="submit"
                className="btn btn-primary"
                disabled={pwSaving || !pw.current || !pw.next || !pw.confirm}
              >
                {pwSaving ? <Icon name="clock" className="spin" /> : <Icon name="save" />}
                {pwSaving ? "Đang đổi…" : "Đổi mật khẩu"}
              </button>
            </div>
          </form>
        </>
      )}

      {tab === "preferences" && (
        <div className="card settings-card">
          <div className="section-head">
            <span className="section-ic">
              <Icon name="list" />
            </span>
            <div>
              <h3 className="section-title">Tùy chọn mặc định</h3>
              <p className="section-sub">
                Tự điền sẵn khi bạn tạo bài học mới. Lưu trên trình duyệt này.
              </p>
            </div>
          </div>
          <div className="row">
            <div className="col">
              <label htmlFor="pref-grade">Khối lớp mặc định</label>
              <select
                id="pref-grade"
                value={prefs.grade_level}
                onChange={(e) => setPrefs((p) => ({ ...p, grade_level: Number(e.target.value) }))}
              >
                {GRADES.map((g) => (
                  <option key={g} value={g}>
                    Lớp {g}
                  </option>
                ))}
              </select>
            </div>
            <div className="col">
              <label htmlFor="pref-series">Bộ sách mặc định</label>
              <select
                id="pref-series"
                value={prefs.textbook_series}
                onChange={(e) => setPrefs((p) => ({ ...p, textbook_series: e.target.value }))}
              >
                {SERIES.map((s) => (
                  <option key={s.value} value={s.value}>
                    {s.label}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div className="form-actions settings-actions">
            <button type="button" className="btn btn-primary" onClick={savePrefs}>
              <Icon name="save" /> Lưu tùy chọn
            </button>
          </div>
        </div>
      )}

      {tab === "subscription" && (
        <div className="card settings-card">
          <div className="section-head">
            <span className="section-ic">
              <Icon name="sparkles" />
            </span>
            <div>
              <h3 className="section-title">Gói dịch vụ</h3>
              <p className="section-sub">Quản lý gói sử dụng của bạn.</p>
            </div>
          </div>
          <div className="sub-status">
            <span className="sub-status-ic">
              <Icon name="info" />
            </span>
            <div>
              <strong>Bạn đang dùng bản miễn phí</strong>
              <p className="muted">
                Hiện chưa có gói trả phí. Bạn dùng đầy đủ tính năng soạn giáo án theo hạn mức
                chung của hệ thống.
              </p>
            </div>
          </div>
          <p className="muted small settings-note">
            <Icon name="info" /> Hạn mức sử dụng do quản trị viên cấu hình. Cần tăng hạn mức? Liên
            hệ qua trang Hỗ trợ.
          </p>
        </div>
      )}

      {toast && <Toast message={toast} onClose={() => setToast("")} />}
    </div>
  );
}
