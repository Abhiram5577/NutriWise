/**
 * Longitudinal Progress API — 4, 8, and 12-week deficiency risk and adherence tracking.
 */
import apiClient from './client';

export async function getLongitudinalProgress(weeks = 12) {
  const response = await apiClient.get('/api/progress/longitudinal', {
    params: { weeks },
  });
  return response.data;
}
