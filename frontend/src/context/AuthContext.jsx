/**
 * AuthContext — global authentication state management.
 *
 * Provides: user, token, loading, login(), register(), logout()
 * Stores access token and refresh token in localStorage and auto-loads user on mount.
 * Injects Authorization header into the shared Axios client.
 */
import { createContext, useContext, useState, useEffect, useCallback } from 'react';
import apiClient from '../api/client';
import { loginUser, registerUser, getCurrentUser } from '../api/auth';
import { getHealthProfile } from '../api/healthProfile';

const AuthContext = createContext(null);

const TOKEN_KEY = 'nutriwise_token';
const REFRESH_TOKEN_KEY = 'nutriwise_refresh_token';

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY));
  const [loading, setLoading] = useState(true);
  const [hasProfile, setHasProfile] = useState(null);
  const [profileData, setProfileData] = useState(null);
  const [profileLoading, setProfileLoading] = useState(false);

  const refreshProfile = useCallback(async () => {
    setProfileLoading(true);
    try {
      const data = await getHealthProfile();
      setProfileData(data);
      setHasProfile(true);
      return data;
    } catch (err) {
      if (err.response?.status === 404) {
        setProfileData(null);
        setHasProfile(false);
      } else {
        setHasProfile(true);
      }
      return null;
    } finally {
      setProfileLoading(false);
    }
  }, []);

  const setProfileState = useCallback((savedData) => {
    setProfileData(savedData);
    setHasProfile(true);
  }, []);

  // Set/clear the default Authorization header on the shared Axios client
  const syncAuthHeader = useCallback((t) => {
    if (t) {
      apiClient.defaults.headers.common['Authorization'] = `Bearer ${t}`;
    } else {
      delete apiClient.defaults.headers.common['Authorization'];
    }
  }, []);

  // On mount (or token change), try to load the current user
  useEffect(() => {
    async function loadUser() {
      if (!token) {
        setUser(null);
        setLoading(false);
        syncAuthHeader(null);
        return;
      }

      syncAuthHeader(token);
      try {
        const userData = await getCurrentUser(token);
        setUser(userData);
        await refreshProfile();
      } catch {
        // Token is invalid/expired — clear everything
        localStorage.removeItem(TOKEN_KEY);
        localStorage.removeItem(REFRESH_TOKEN_KEY);
        setToken(null);
        setUser(null);
        setHasProfile(null);
        setProfileData(null);
        syncAuthHeader(null);
      } finally {
        setLoading(false);
      }
    }

    loadUser();

    // Listen for session expired events dispatched by API client interceptor
    const handleSessionExpired = () => {
      setToken(null);
      setUser(null);
      syncAuthHeader(null);
    };

    window.addEventListener('nutriwise:session-expired', handleSessionExpired);
    return () => {
      window.removeEventListener('nutriwise:session-expired', handleSessionExpired);
    };
  }, [token, syncAuthHeader]);

  const login = async ({ email, password }) => {
    const data = await loginUser({ email, password });
    localStorage.setItem(TOKEN_KEY, data.access_token);
    if (data.refresh_token) {
      localStorage.setItem(REFRESH_TOKEN_KEY, data.refresh_token);
    }
    setToken(data.access_token);
    syncAuthHeader(data.access_token);

    const userData = await getCurrentUser(data.access_token);
    setUser(userData);
    await refreshProfile();
    return userData;
  };

  const register = async ({ name, email, username, password }) => {
    const userData = await registerUser({ name, email, username, password });
    return userData;
  };

  const logout = () => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(REFRESH_TOKEN_KEY);
    setToken(null);
    setUser(null);
    setHasProfile(null);
    setProfileData(null);
    syncAuthHeader(null);
  };

  const value = {
    user,
    token,
    loading,
    isAuthenticated: !!user,
    hasProfile,
    profileData,
    profileLoading,
    refreshProfile,
    setProfileState,
    login,
    register,
    logout,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}
