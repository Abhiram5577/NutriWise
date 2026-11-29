import client from './client';

export const recipesApi = {
  search: async (params = {}) => {
    const response = await client.get('/api/recipes', { params });
    return response.data;
  },
  getById: async (id) => {
    const response = await client.get(`/api/recipes/${id}`);
    return response.data;
  },
};

export default recipesApi;
