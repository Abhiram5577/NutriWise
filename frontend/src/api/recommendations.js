/**
 * Recommendations API service for NutriWise
 */
import apiClient from './client';

export const getMyRecommendations = async (params = {}) => {
  const response = await apiClient.post('/api/recommendations/me', params);
  return response.data;
};

export const getDemoRecommendations = async (demoPayload) => {
  const response = await apiClient.post('/api/recommendations/demo', demoPayload);
  return response.data;
};

export const getRecommendationCatalog = async () => {
  const response = await apiClient.get('/api/recommendations/catalog');
  return response.data;
};
