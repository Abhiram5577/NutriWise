import client from './client';

export const progressApi = {
  getMe: async (asOf = null) => {
    const params = asOf ? { as_of: asOf } : {};
    const response = await client.get('/progress/me', { params });
    return response.data;
  },
};

export default progressApi;

