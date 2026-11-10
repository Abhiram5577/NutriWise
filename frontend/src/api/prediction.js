/**
 * Prediction API service for NutriWise ML Engine
 */
import apiClient from './client';

export const getPrediction = async (data) => {
  const response = await apiClient.post('/api/predict', data);
  return response.data;
};

export const getPredictionFromApp = async (appData) => {
  const response = await apiClient.post('/api/predict/from-app', appData);
  return response.data;
};

export const getPredictionForMe = async (params = {}) => {
  const response = await apiClient.post('/api/predict/me', params);
  return response.data;
};

export const getPredictionDemo = async (demoPayload) => {
  const response = await apiClient.post('/api/predict/demo', demoPayload);
  return response.data;
};

