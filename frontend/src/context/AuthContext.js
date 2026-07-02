import { createContext, useContext, useEffect, useState, useCallback } from "react";
import api, { extractError } from "@/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  // null = checking, false = logged out, object = user
  const [user, setUser] = useState(null);

  const refresh = useCallback(async () => {
    try {
      const { data } = await api.get("/auth/me");
      setUser(data);
    } catch (e) {
      setUser(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const login = async (username, password) => {
    try {
      const { data } = await api.post("/auth/login", { username, password });
      setUser(data);
      return { ok: true };
    } catch (e) {
      return { ok: false, error: extractError(e, "Login fehlgeschlagen") };
    }
  };
  const register = async (username, password, company_name) => {
    try {
      const { data } = await api.post("/auth/register", { username, password, company_name });
      setUser(data);
      return { ok: true };
    } catch (e) {
      return { ok: false, error: extractError(e, "Registrierung fehlgeschlagen") };
    }
  };
  const logout = async () => {
    try {
      await api.post("/auth/logout");
    } catch (_) {}
    setUser(false);
  };

  return (
    <AuthContext.Provider value={{ user, login, register, logout, refresh }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
