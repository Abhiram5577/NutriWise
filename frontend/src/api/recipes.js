import client from './client';

export const recipesApi = {
  search: async (params = {}) => {
    const response = await client.get('/recipes', { params });
    return response.data;
  },
  getById: async (id) => {
    const response = await client.get(`/recipes/${id}`);
    return response.data;
  },
};

export default recipesApi;

