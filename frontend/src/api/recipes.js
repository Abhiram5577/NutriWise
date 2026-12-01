/**
 * Recipes API — open recipe search and meal-linked recipe lookup.
 */
import apiClient from './client';

export async function getRecipeForMeal(itemId) {
  const response = await apiClient.get(`/api/recipes/for-meal/${itemId}`);
  return response.data;
}

export async function searchRecipes(q) {
  const response = await apiClient.get('/api/recipes/search', { params: { q } });
  return response.data;
}
