import { createContext, useContext, useEffect, useState } from "react";
import { authApi } from "../api/clients";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem("accessToken");
    if (!token) {
      setLoading(false);
      return;
    }

    authApi
      .me()
      .then((profile) => setUser(profile))
      .catch(() => {
        localStorage.removeItem("accessToken");
        localStorage.removeItem("refreshToken");
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  const saveSession = (data) => {
    localStorage.setItem("accessToken", data.access);
    localStorage.setItem("refreshToken", data.refresh);
    setUser(data.user);
  };

  const login = async (username, password) => {
    const data = await authApi.login({ username, password });
    saveSession(data);
    return data.user;
  };

  const register = async (username, email, password) => {
    const data = await authApi.register({ username, email, password });
    saveSession(data);
    return data.user;
  };

  const logout = () => {
    localStorage.removeItem("accessToken");
    localStorage.removeItem("refreshToken");
    setUser(null);
  };

  const isModerator = Boolean(
    user && (user.role === "MODERATOR" || user.role === "ADMIN")
  );

  return (
    <AuthContext.Provider
      value={{ user, loading, isModerator, login, register, logout }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth має викликатися всередині AuthProvider");
  }
  return ctx;
}
