import { createContext, useContext, useEffect, useState } from "react";
import { api, getToken, setToken } from "./api";

const AuthCtx = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [health, setHealth] = useState(null);

  useEffect(() => {
    api("/api/health").then(setHealth).catch(() => setHealth(null));
    if (!getToken()) { setLoading(false); return; }
    api("/api/auth/me").then(setUser).catch(() => setToken(null)).finally(() => setLoading(false));
  }, []);

  const login = async (email, password) => {
    const r = await api("/api/auth/login", { method: "POST", body: { email, password } });
    setToken(r.token); setUser(r.user);
  };
  const register = async (name, email, password, language) => {
    const r = await api("/api/auth/register", { method: "POST", body: { name, email, password, language } });
    setToken(r.token); setUser(r.user);
  };
  const logout = () => { setToken(null); setUser(null); };

  return (
    <AuthCtx.Provider value={{ user, setUser, loading, login, register, logout, health }}>
      {children}
    </AuthCtx.Provider>
  );
}

export const useAuth = () => useContext(AuthCtx);
