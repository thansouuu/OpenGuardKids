// File: src/services/ogkApi.js
// Mọi lời gọi REST của web phụ huynh tới OGK-Server nằm ở đây.
import api from './api';

const ogkApi = {
  getProfile: () => api.get('/auth/me'),
  login: (body) => api.post('/auth/login', body),
  register: (body) => api.post('/auth/register', body),
  logout: () => api.post('/auth/logout'),
  setupTotp: () => api.post('/auth/totp/setup'),
  enableTotp: (body) => api.post('/auth/totp/enable', body),
  disableTotp: (body) => api.post('/auth/totp/disable', body),
  forgotPassword: (body) => api.post('/auth/password/forgot', body),
  checkResetToken: (token) => api.get('/auth/password/reset/check', { params: { token } }),
  resetPassword: (body) => api.post('/auth/password/reset', body),

  getPolicy: (childId) => api.get(`/policy/${childId}`),
  updatePolicy: (childId, patch) => api.put(`/policy/${childId}`, patch),
  getReport: (childId, period) => api.get(`/reports/${childId}/summary`, { params: { period } }),
  getAuditLog: (childId) => api.get(`/audit/${childId}`, { params: { page: 1, limit: 50 } }),
  wipeChildData: (childId) => api.delete(`/children/${childId}/data`),

  reviewRequest: (requestId, body) => api.post(`/requests/${requestId}/review`, body),
  sendUrgentCommand: (childId, body) => api.post(`/commands/${childId}/urgent`, body),
  generatePairingCode: (body) => api.post('/enroll/generate-code', body),
};

export default ogkApi;
