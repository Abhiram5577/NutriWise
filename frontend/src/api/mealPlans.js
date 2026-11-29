import client from './client';

export const mealPlansApi = {
  getCurrent: async () => {
    const response = await client.get('/api/meal-plans/current');
    return response.data;
  },
  generate: async (payload = {}) => {
    const response = await client.post('/api/meal-plans/generate', payload);
    return response.data;
  },
};

export default mealPlansApi;
