// File: src/services/api.js
import axios from 'axios';

const api = axios.create({
  baseURL: '/api/v1', // Vite proxy chuyển tiếp sang OGK-Server http://127.0.0.1:8000
  timeout: 10000,
  withCredentials: true, // FE-04: phiên nằm trong Cookie HttpOnly, JavaScript không đọc được
});

// CSRF token chỉ giữ trong bộ nhớ; tải lại trang thì lấy lại qua GET /auth/me
let csrfToken = null;
export const setCsrfToken = (token) => {
  csrfToken = token || null;
};

// Bản cũ lưu JWT 12 giờ trong localStorage (mọi XSS đều đọc được) -> xóa nếu còn sót lại
localStorage.removeItem('access_token');
localStorage.removeItem('csrf_token');

api.interceptors.request.use((config) => {
  if (csrfToken) {
    config.headers['X-CSRF-Token'] = csrfToken;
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
