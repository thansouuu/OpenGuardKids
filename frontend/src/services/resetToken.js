// File: src/services/resetToken.js
// NC-11a: lấy token đặt lại mật khẩu từ liên kết trong thư.
// Đọc token 1 lần rồi xóa khỏi thanh địa chỉ để không nằm lại trong lịch sử trình duyệt
export const takeResetTokenFromUrl = () => {
  const params = new URLSearchParams(window.location.search);
  const token = params.get('reset_token');
  if (token) {
    params.delete('reset_token');
    const query = params.toString();
    window.history.replaceState(null, '', `${window.location.pathname}${query ? `?${query}` : ''}${window.location.hash}`);
  }
  return token;
};
