/**
 * Deficiency Risk Assessment API client for NutriWise Milestone 2.
 * Connects to authenticated FastAPI /api/deficiency-risk/* endpoints.
 */
import apiClient from './client';

export const assessDeficiencyRisk = async () => {
  const response = await apiClient.post('/api/deficiency-risk/assess');
  return response.data;
};

export const getAssessmentHistory = async () => {
  const response = await apiClient.get('/api/deficiency-risk/history');
  return response.data;
};

export const getAssessmentById = async (assessmentId) => {
  const response = await apiClient.get(`/api/deficiency-risk/history/${assessmentId}`);
  return response.data;
};
