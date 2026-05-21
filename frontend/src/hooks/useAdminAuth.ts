import { useState, useEffect, useCallback } from 'react';
import { isAuthenticated, login as apiLogin, clearToken, setToken } from '../api/adminClient';

export function useAdminAuth() {
  const [authenticated, setAuthenticated] = useState(isAuthenticated);
  const [loggingIn, setLoggingIn] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setAuthenticated(isAuthenticated());
  }, []);

  const login = useCallback(async (password: string) => {
    setLoggingIn(true);
    setError(null);
    try {
      const data = await apiLogin(password);
      setToken(data.access_token);
      setAuthenticated(true);
      return true;
    } catch (e: any) {
      const msg = e.status === 401 ? 'Неверный пароль' : 'Ошибка соединения с сервером';
      setError(msg);
      return false;
    } finally {
      setLoggingIn(false);
    }
  }, []);

  const logout = useCallback(() => {
    clearToken();
    setAuthenticated(false);
  }, []);

  return { authenticated, loggingIn, error, login, logout };
}
