import { describe, it, expect } from 'vitest';
import client from '../api/client';
import { assessDeficiencyRisk, getAssessmentHistory, getAssessmentById } from '../api/deficiencyRisk';

describe('Frontend API Client & Module Integrity', () => {
  it('client has expected base configuration', () => {
    expect(client.defaults.baseURL).toBeDefined();
    expect(client.interceptors.request).toBeDefined();
    expect(client.interceptors.response).toBeDefined();
  });

  it('deficiencyRisk API exposes assess, getAssessmentHistory, and getAssessmentById', () => {
    expect(typeof assessDeficiencyRisk).toBe('function');
    expect(typeof getAssessmentHistory).toBe('function');
    expect(typeof getAssessmentById).toBe('function');
  });
});
