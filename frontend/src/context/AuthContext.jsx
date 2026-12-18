import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [sites, setSites] = useState([]);
  const [selectedSiteId, setSelectedSiteId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [backendError, setBackendError] = useState("");

  const refreshSession = useCallback(async () => {
    const token = localStorage.getItem("ws_access_token");
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      setBackendError("");
      const me = await api.me();
      setUser(me);
      const siteList = await api.listSites();
      setSites(siteList);
      if (siteList.length > 0) {
        setSelectedSiteId((prev) => (prev && siteList.some((s) => s.id === prev) ? prev : siteList[0].id));
      }
    } catch (err) {
      if (!err.response) {
        setBackendError("Backend API is currently unreachable. Verify the server is running and retry.");
      } else if (err.response.status === 401) {
        localStorage.removeItem("ws_access_token");
        localStorage.removeItem("ws_refresh_token");
        setUser(null);
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshSession();
  }, [refreshSession]);

  const login = async (email, password) => {
    const data = await api.login({ email, password });
    localStorage.setItem("ws_access_token", data.access_token);
    localStorage.setItem("ws_refresh_token", data.refresh_token);
    setUser(data.user);
    const siteList = await api.listSites();
    setSites(siteList);
    if (siteList.length > 0) {
      setSelectedSiteId(siteList[0].id);
    }
    return data.user;
  };

  const register = async (payload) => {
    const data = await api.register(payload);
    localStorage.setItem("ws_access_token", data.access_token);
    localStorage.setItem("ws_refresh_token", data.refresh_token);
    setUser(data.user);
    setSites([]);
    return data.user;
  };

  const logout = () => {
    localStorage.removeItem("ws_access_token");
    localStorage.removeItem("ws_refresh_token");
    setUser(null);
    setSites([]);
    setSelectedSiteId(null);
  };

  const reloadSites = async () => {
    const siteList = await api.listSites();
    setSites(siteList);
    if (siteList.length > 0 && !siteList.some((s) => s.id === selectedSiteId)) {
      setSelectedSiteId(siteList[0].id);
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        sites,
        selectedSiteId,
        setSelectedSiteId,
        reloadSites,
        loading,
        backendError,
        login,
        register,
        logout,
        refreshSession,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
