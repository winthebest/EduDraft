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
  }

  async function loginWithGoogle(credential) {
    const res = await api.googleLogin(credential);
    setUser(res.user);
  }

  async function register(email, password, displayName) {
    const res = await api.register(email, password, displayName);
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
    <AuthContext.Provider value={{ user, loading, login, loginWithGoogle, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
