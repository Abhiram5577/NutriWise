import { describe, it, expect } from 'vitest';
import client from '../api/client';
import mealPlansApi from '../api/mealPlans';
import recipesApi from '../api/recipes';
import progressApi from '../api/progress';

describe('Frontend API Client & Module Integrity', () => {
  it('client has expected base configuration', () => {
    expect(client.defaults.baseURL).toBeDefined();
    expect(client.interceptors.request).toBeDefined();
    expect(client.interceptors.response).toBeDefined();
  });

  it('mealPlansApi exposes getCurrent and generate methods', () => {
    expect(typeof mealPlansApi.getCurrent).toBe('function');
    expect(typeof mealPlansApi.generate).toBe('function');
  });

  it('recipesApi exposes search and getById methods', () => {
    expect(typeof recipesApi.search).toBe('function');
    expect(typeof recipesApi.getById).toBe('function');
  });

  it('progressApi exposes getMe method', () => {
    expect(typeof progressApi.getMe).toBe('function');
  });
});

