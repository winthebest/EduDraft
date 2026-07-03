import { createContext, useContext, useEffect, useState } from "react";
import { api } from "./api.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    localStorage.removeItem("edudraft_token");
    localStorage.removeItem("edudraft_user");

    api.me()
      .then((currentUser) => {
        if (!cancelled) setUser(currentUser);
      })
      .catch(() => {
        if (!cancelled) setUser(null);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  async function login(email, password) {
    const res = await api.login(email, password);
    setUser(res.user);
    return res.user;
  }

  async function loginWithGoogle(credential) {
    const res = await api.googleLogin(credential);
    setUser(res.user);
    return res.user;
  }

  // Nút "dùng thử nhanh" ở màn đăng nhập: backend tự tạo acc demo + set cookie phiên.
  async function demoLogin(kind) {
    const res = await api.demoLogin(kind);
    setUser(res.user);
    return res.user;
  }

  async function register(email, password, displayName) {
    const res = await api.register(email, password, displayName);
    setUser(res.user); // đăng ký xong đăng nhập luôn (backend đã set cookie phiên)
    return res;
  }

  async function logout() {
    try {
      await api.logout();
    } catch {
      /* token có thể đã hết hạn */
    }
    localStorage.removeItem("edudraft_token");
    localStorage.removeItem("edudraft_user");
    setUser(null);
  }

  return (
    <AuthContext.Provider value={{ user, setUser, loading, login, loginWithGoogle, demoLogin, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);

// Phân quyền admin: admin chính có toàn quyền; admin phụ (admin_viewer) CHỈ XEM.
export const isAnyAdmin = (u) => u?.role === "admin" || u?.role === "admin_viewer";
export const canAdminWrite = (u) => u?.role === "admin";

// Nhãn + class badge cho từng vai trò (dùng ở bảng người dùng / chi tiết).
export const ROLE_META = {
  admin: { label: "Quản trị", cls: "approved" },
  admin_viewer: { label: "Quản trị (chỉ xem)", cls: "exported" },
  user: { label: "Người dùng", cls: "draft" },
};
