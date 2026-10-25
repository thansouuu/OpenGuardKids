import React, { createContext, useContext, useState, useEffect } from "react";

const AppContext = createContext(null);

export function AppProvider({ children: reactChildren }) {
  const [accessToken, setAccessToken] = useState(() => localStorage.getItem("ogk_access_token") || null);
  const [csrfToken, setCsrfToken] = useState(() => localStorage.getItem("ogk_csrf_token") || null);
  const [user, setUser] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem("ogk_user") || "null");
    } catch {
      return null;
    }
  });

  const [childrenList, setChildrenList] = useState([]);
  const [selectedChildId, setSelectedChildId] = useState(null);
  const [toast, setToast] = useState(null);

  const showToast = (message, type = "info") => {
    setToast({ message, type, id: Date.now() });
  };

  const getAuthHeaders = (extra = {}) => {
    const headers = { "Content-Type": "application/json", ...extra };
    if (accessToken) headers["Authorization"] = `Bearer ${accessToken}`;
    if (csrfToken) headers["X-CSRF-Token"] = csrfToken;
    return headers;
  };

  const fetchParentProfile = async (tokenOverride = null) => {
    const token = tokenOverride || accessToken;
    if (!token) return null;
    try {
      const res = await fetch("/api/v1/auth/me", {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!res.ok) {
        if (res.status === 401) {
          handleLogoutLocal();
        }
        return null;
      }
      const data = await res.json();
      setUser({ id: data.id, email: data.email, full_name: data.full_name, role: data.role });
      setChildrenList(data.children || []);
      if (data.children && data.children.length > 0) {
        setSelectedChildId((prev) => {
          if (prev && data.children.some((c) => c.id === prev)) return prev;
          return data.children[0].id;
        });
      }
      return data;
    } catch {
      return null;
    }
  };

  const saveLoginSession = (loginData) => {
    setAccessToken(loginData.access_token);
    setCsrfToken(loginData.csrf_token);
    setUser(loginData.user);
    localStorage.setItem("ogk_access_token", loginData.access_token);
    localStorage.setItem("ogk_csrf_token", loginData.csrf_token);
    localStorage.setItem("ogk_user", JSON.stringify(loginData.user));
  };

  const handleLogoutLocal = () => {
    setAccessToken(null);
    setCsrfToken(null);
    setUser(null);
    setChildrenList([]);
    localStorage.removeItem("ogk_access_token");
    localStorage.removeItem("ogk_csrf_token");
    localStorage.removeItem("ogk_user");
  };

  const logoutParent = async () => {
    try {
      await fetch("/api/v1/auth/logout", {
        method: "POST",
        headers: getAuthHeaders(),
      });
    } catch {
      // ignore
    }
    handleLogoutLocal();
    showToast("Đã đăng xuất.", "info");
  };

  useEffect(() => {
    if (accessToken) {
      fetchParentProfile();
    }
  }, []);

  const selectedChild = childrenList.find((c) => c.id === selectedChildId) || childrenList[0] || null;

  return (
    <AppContext.Provider
      value={{
        accessToken,
        csrfToken,
        user,
        childrenList,
        selectedChild,
        selectedChildId,
        setSelectedChildId,
        toast,
        setToast,
        showToast,
        getAuthHeaders,
        saveLoginSession,
        logoutParent,
        fetchParentProfile,
      }}
    >
      {reactChildren}
    </AppContext.Provider>
  );
}

export function useApp() {
  return useContext(AppContext);
}
