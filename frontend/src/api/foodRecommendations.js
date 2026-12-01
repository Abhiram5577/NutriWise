/**
 * Food Recommendations API — restriction-aware deficiency-to-food engine.
 */
import apiClient from './client';

export async function getFoodRecommendations() {
  const response = await apiClient.get('/api/food-recommendations/');
  return response.data;
}

export async function verifyFoodNutrients(q) {
  const response = await apiClient.get('/api/food-recommendations/verify-food', {
    params: { q },
  });
  return response.data;
}
