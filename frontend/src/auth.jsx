import { createContext, useContext, useState } from "react";
import { api } from "./api.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem("edudraft_token"));
  const [user, setUser] = useState(() => {
    const raw = localStorage.getItem("edudraft_user");
    return raw ? JSON.parse(raw) : null;
  });

  async function login(email, password) {
    const res = await api.login(email, password);
    localStorage.setItem("edudraft_token", res.token);
    localStorage.setItem("edudraft_user", JSON.stringify(res.user));
    setToken(res.token);
    setUser(res.user);
  }

  async function register(email, password, displayName) {
    const res = await api.register(email, password, displayName);
    localStorage.setItem("edudraft_token", res.token);
    localStorage.setItem("edudraft_user", JSON.stringify(res.user));
    setToken(res.token);
    setUser(res.user);
  }

  async function logout() {
    try {
      await api.logout();
    } catch {
      /* token có thể đã hết hạn */
    }
    localStorage.removeItem("edudraft_token");
    localStorage.removeItem("edudraft_user");
    setToken(null);
    setUser(null);
  }

  return (
    <AuthContext.Provider value={{ token, user, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
