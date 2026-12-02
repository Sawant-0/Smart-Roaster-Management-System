import React, { createContext, useContext, useEffect, useState } from 'react';
import api from '../services/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const raw = localStorage.getItem('smart_roster_user');
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem('smart_roster_token');
    if (!token) {
      setLoading(false);
      return;
    }
    api
      .get('/auth/me')
      .then((res) => {
        setUser(res.data);
        localStorage.setItem('smart_roster_user', JSON.stringify(res.data));
      })
      .catch(() => {
        localStorage.removeItem('smart_roster_token');
        localStorage.removeItem('smart_roster_user');
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  const login = async (email, password) => {
    const res = await api.post('/auth/login', { email, password });
    localStorage.setItem('smart_roster_token', res.data.access_token);
    localStorage.setItem('smart_roster_user', JSON.stringify(res.data.user));
    setUser(res.data.user);
    return res.data.user;
  };

  const logout = () => {
    localStorage.removeItem('smart_roster_token');
    localStorage.removeItem('smart_roster_user');
    setUser(null);
  };

  const role = user?.role || '';
  const isAdmin = role === 'ADMIN';
  const isOpsManager = role === 'OPERATIONS_MANAGER' || isAdmin;
  const isPodLead = role === 'POD_LEAD';

  return (
    <AuthContext.Provider
      value={{ user, loading, login, logout, role, isAdmin, isOpsManager, isPodLead }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
