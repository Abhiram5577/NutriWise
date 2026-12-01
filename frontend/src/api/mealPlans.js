/**
 * Meal Plans API — 7-day personalized meal planner.
 */
import apiClient from './client';

export async function getCurrentMealPlan() {
  const response = await apiClient.get('/api/meal-plans/current');
  return response.data;
}

export async function generateMealPlan() {
  const response = await apiClient.post('/api/meal-plans/generate');
  return response.data;
}

export async function toggleMealItem(itemId) {
  const response = await apiClient.patch(`/api/meal-plans/items/${itemId}/toggle`);
  return response.data;
}

export async function replaceMealItem(itemId) {
  const response = await apiClient.patch(`/api/meal-plans/items/${itemId}/replace`);
  return response.data;
}

export async function logMealToDiary(itemId) {
  const response = await apiClient.post(`/api/meal-plans/items/${itemId}/log-diary`);
  return response.data;
}
