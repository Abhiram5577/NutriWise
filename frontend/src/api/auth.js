/**
 * Auth API functions — register, login, account updates, password change, deletion.
 */
import apiClient, { setStoredTokens } from './client';

export async function registerUser({ name, email, username, password }) {
  const response = await apiClient.post('/api/auth/register', {
    name,
    email,
    username,
    password,
  });
  return response.data;
}

export async function loginUser({ email, password }) {
  const response = await apiClient.post('/api/auth/login', {
    email,
    password,
  });
  return response.data;
}

export async function getCurrentUser(token) {
  const config = token ? { headers: { Authorization: `Bearer ${token}` } } : {};
  const response = await apiClient.get('/api/auth/me', config);
  return response.data;
}

export async function updateCurrentUser(payload) {
  const response = await apiClient.put('/api/auth/me', payload);
  return response.data;
}

export async function changeUserPassword({ current_password, new_password }) {
  const response = await apiClient.post('/api/auth/change-password', {
    current_password,
    new_password,
  });
  if (response.data?.access_token) {
    setStoredTokens(response.data.access_token, response.data.refresh_token);
  }
  return response.data;
}

export async function deleteCurrentUser(password) {
  await apiClient.delete('/api/auth/me', {
    data: { password },
  });
}
