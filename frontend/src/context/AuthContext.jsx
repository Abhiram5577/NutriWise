/**
 * AuthContext — global authentication state management.
 */
import { createContext, useContext, useState, useEffect, useCallback } from 'react';
import apiClient from '../api/client';
import { loginUser, registerUser, getCurrentUser, updateCurrentUser } from '../api/auth';
import { getHealthProfile } from '../api/healthProfile';

const AuthContext = createContext(null);

const TOKEN_KEY = 'nutriwise_token';
const REFRESH_TOKEN_KEY = 'nutriwise_refresh_token';

function readStoredToken() {
  return localStorage.getItem(TOKEN_KEY) || sessionStorage.getItem(TOKEN_KEY);
}

function clearStoredTokens() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(REFRESH_TOKEN_KEY);
  sessionStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem(REFRESH_TOKEN_KEY);
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(readStoredToken);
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

  const syncAuthHeader = useCallback((t) => {
    if (t) {
      apiClient.defaults.headers.common['Authorization'] = `Bearer ${t}`;
    } else {
      delete apiClient.defaults.headers.common['Authorization'];
    }
  }, []);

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
        clearStoredTokens();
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

    const handleSessionExpired = () => {
      clearStoredTokens();
      setToken(null);
      setUser(null);
      syncAuthHeader(null);
    };

    window.addEventListener('nutriwise:session-expired', handleSessionExpired);
    return () => {
      window.removeEventListener('nutriwise:session-expired', handleSessionExpired);
    };
  }, [token, syncAuthHeader, refreshProfile]);

  const login = async ({ email, password, rememberMe = true }) => {
    const data = await loginUser({ email, password });
    clearStoredTokens();
    const storage = rememberMe ? localStorage : sessionStorage;
    storage.setItem(TOKEN_KEY, data.access_token);
    if (data.refresh_token) {
      storage.setItem(REFRESH_TOKEN_KEY, data.refresh_token);
    }
    setToken(data.access_token);
    syncAuthHeader(data.access_token);

    const userData = await getCurrentUser(data.access_token);
    setUser(userData);
    await refreshProfile();
    return userData;
  };

  const register = async ({ name, email, username, password }) => {
    return registerUser({ name, email, username, password });
  };

  const updateUserProfile = useCallback(async (payload) => {
    const updated = await updateCurrentUser(payload);
    setUser(updated);
    return updated;
  }, []);

  const logout = useCallback(() => {
    clearStoredTokens();
    setToken(null);
    setUser(null);
    setHasProfile(null);
    setProfileData(null);
    syncAuthHeader(null);
  }, [syncAuthHeader]);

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
    updateUserProfile,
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
