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
  updateRequestNote: (requestId, note) => api.patch(`/requests/${requestId}/note`, { parent_response_note: note }),
  sendUrgentCommand: (childId, body) => api.post(`/commands/${childId}/urgent`, body),
  generatePairingCode: (body) => api.post('/enroll/generate-code', body),

  // Vai trò admin (D5): chỉ số liệu tổng hợp và mở khóa tài khoản
  getAdminOverview: () => api.get('/admin/overview'),
  unlockUser: (userId) => api.post(`/admin/users/${userId}/unlock`),

  // Tính năng nâng cao (NC)
  exportReportCsv: (childId, period) =>
    api.get(`/reports/${childId}/export`, { params: { period, format: 'csv' }, responseType: 'blob' }),
  getSuggestions: (childId) => api.get(`/reports/${childId}/suggestions`),
  getNotifications: (unreadOnly = false) => api.get('/notifications', { params: { unread: unreadOnly ? 1 : 0 } }),
  markNotificationRead: (id) => api.post(`/notifications/${id}/read`),
  markAllNotificationsRead: () => api.post('/notifications/read-all'),
  listMessages: (childId) => api.get(`/messages/${childId}`),
  sendMessage: (childId, body) => api.post(`/messages/${childId}`, body),
  listReminders: (childId) => api.get(`/reminders/${childId}`),
  createReminder: (childId, body) => api.post(`/reminders/${childId}`, body),
  deleteReminder: (childId, id) => api.delete(`/reminders/${childId}/${id}`),
  listTasks: (childId) => api.get(`/tasks/${childId}`),
  createTask: (childId, body) => api.post(`/tasks/${childId}`, body),
  deleteTask: (childId, id) => api.delete(`/tasks/${childId}/${id}`),
  reviewTask: (childId, id, body) => api.post(`/tasks/${childId}/${id}/review`, body),
};

export default ogkApi;
