// File: src/services/api.js
import axios from 'axios';

const api = axios.create({
  baseURL: '/api/v1', // Vite proxy chuyển tiếp sang OGK-Server http://127.0.0.1:8000
  timeout: 10000,
});

// Tự động đính kèm JWT access_token & CSRF token (F5) từ localStorage vào mọi request
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  const csrf = localStorage.getItem('csrf_token');
  if (csrf) {
    config.headers['X-CSRF-Token'] = csrf;
  }
  return config;
});

// Chuyển lỗi của FastAPI (chuỗi hoặc mảng 422 [{loc, msg}]) thành 1 câu dễ đọc
export const getErrorMessage = (err, fallback = 'Không thể kết nối máy chủ OGK-Server.') => {
  const detail = err?.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail.map((d) => d?.msg || String(d)).join('; ');
  }
  return fallback;
};

export default api;
