/**
 * Axios API client configured from environment variables.
 * Includes automatic JWT refresh token interceptor.
 */
import axios from 'axios';

const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const TOKEN_KEY = 'nutriwise_token';
const REFRESH_TOKEN_KEY = 'nutriwise_refresh_token';

const apiClient = axios.create({
  baseURL: BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 15000,
});

// Flag to avoid multiple simultaneous refresh requests
let isRefreshing = false;
let failedQueue = [];

const processQueue = (error, token = null) => {
  failedQueue.forEach((prom) => {
    if (error) {
      prom.reject(error);
    } else {
      prom.resolve(token);
    }
  });
  failedQueue = [];
};

// Response interceptor with automatic 401 refresh token exchange
apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;

    // Check if error is 401 and request was not already retried
    if (error.response?.status === 401 && originalRequest && !originalRequest._retry) {
      const isAuthUrl =
        originalRequest.url?.includes('/api/auth/login') ||
        originalRequest.url?.includes('/api/auth/register') ||
        originalRequest.url?.includes('/api/auth/refresh');

      if (!isAuthUrl) {
        const useSession = !localStorage.getItem(REFRESH_TOKEN_KEY) && !!sessionStorage.getItem(REFRESH_TOKEN_KEY);
        const refreshToken = localStorage.getItem(REFRESH_TOKEN_KEY) || sessionStorage.getItem(REFRESH_TOKEN_KEY);

        if (refreshToken) {
          if (isRefreshing) {
            return new Promise((resolve, reject) => {
              failedQueue.push({ resolve, reject });
            })
              .then((token) => {
                originalRequest.headers['Authorization'] = `Bearer ${token}`;
                return apiClient(originalRequest);
              })
              .catch((err) => Promise.reject(err));
          }

          originalRequest._retry = true;
          isRefreshing = true;

          try {
            const refreshResponse = await axios.post(`${BASE_URL}/api/auth/refresh`, {
              refresh_token: refreshToken,
            });

            const { access_token, refresh_token: newRefreshToken } = refreshResponse.data;
            const storage = useSession ? sessionStorage : localStorage;

            storage.setItem(TOKEN_KEY, access_token);
            if (newRefreshToken) {
              storage.setItem(REFRESH_TOKEN_KEY, newRefreshToken);
            }

            apiClient.defaults.headers.common['Authorization'] = `Bearer ${access_token}`;
            originalRequest.headers['Authorization'] = `Bearer ${access_token}`;

            processQueue(null, access_token);
            return apiClient(originalRequest);
          } catch (refreshError) {
            processQueue(refreshError, null);
            localStorage.removeItem(TOKEN_KEY);
            localStorage.removeItem(REFRESH_TOKEN_KEY);
            sessionStorage.removeItem(TOKEN_KEY);
            sessionStorage.removeItem(REFRESH_TOKEN_KEY);
            delete apiClient.defaults.headers.common['Authorization'];
            window.dispatchEvent(new Event('nutriwise:session-expired'));
            return Promise.reject(refreshError);
          } finally {
            isRefreshing = false;
          }
        }
      }
    }

    const message =
      error.response?.data?.detail ||
      error.message ||
      'An unexpected error occurred';

    console.error('[API Error]', message);
    return Promise.reject(error);
  }
);

export function setStoredTokens(accessToken, refreshToken) {
  const useSession =
    !localStorage.getItem(TOKEN_KEY) &&
    !localStorage.getItem(REFRESH_TOKEN_KEY) &&
    (!!sessionStorage.getItem(TOKEN_KEY) || !!sessionStorage.getItem(REFRESH_TOKEN_KEY));
  const storage = useSession ? sessionStorage : localStorage;
  if (accessToken) {
    storage.setItem(TOKEN_KEY, accessToken);
    apiClient.defaults.headers.common['Authorization'] = `Bearer ${accessToken}`;
  }
  if (refreshToken) {
    storage.setItem(REFRESH_TOKEN_KEY, refreshToken);
  }
}

export default apiClient;
