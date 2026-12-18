import React, { createContext, useContext, useEffect, useState } from 'react';
import { apiFetch } from '../api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const raw = localStorage.getItem('acevector_user');
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem('acevector_token');
    if (!token) {
      setLoading(false);
      return;
    }
    apiFetch('/auth/me')
      .then((u) => {
        setUser(u);
        localStorage.setItem('acevector_user', JSON.stringify(u));
      })
      .catch(() => {
        localStorage.removeItem('acevector_token');
        localStorage.removeItem('acevector_user');
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  const setSession = (token, userData) => {
    localStorage.setItem('acevector_token', token);
    localStorage.setItem('acevector_user', JSON.stringify(userData));
    setUser(userData);
  };

  const login = async (email, password) => {
    const data = await apiFetch('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    setSession(data.access_token, data.user);
    return data.user;
  };

  const logout = () => {
    localStorage.removeItem('acevector_token');
    localStorage.removeItem('acevector_user');
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, setSession }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
