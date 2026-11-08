// File: src/pages/AuthPage.jsx
// Đăng nhập / Đăng ký / Quên mật khẩu (NC-11a) / Đặt lại mật khẩu từ liên kết email
import { useEffect, useState } from 'react';
import { ForgotPasswordForm, ResetPasswordForm } from '../components/security/PasswordRecovery';

// Liên kết trong email có dạng /?reset=<token>; đọc một lần rồi xóa khỏi thanh địa chỉ (không để token trong lịch sử)
const readResetTokenFromUrl = () => {
  try {
    return new URLSearchParams(window.location.search).get('reset') || '';
  } catch {
    return '';
  }
};

export default function AuthPage({ authMode, setAuthMode, nameInput, setNameInput, emailInput, setEmailInput, passwordInput, setPasswordInput, totpInput, setTotpInput, authError, setAuthError, authLoading, handleLoginSubmit }) {
  const [resetToken, setResetToken] = useState(readResetTokenFromUrl);

  useEffect(() => {
    if (resetToken) window.history.replaceState(null, '', window.location.pathname);
  }, [resetToken]);

  if (resetToken) {
    return (
      <div className="bg-white rounded-2xl p-5 md:p-6 border border-slate-200 shadow-2xs max-w-md mx-auto">
        <ResetPasswordForm
          token={resetToken}
          onDone={() => {
            setResetToken('');
            setAuthMode('login');
            setAuthError('');
          }}
        />
      </div>
    );
  }

  if (authMode === 'forgot') {
    return (
      <div className="bg-white rounded-2xl p-5 md:p-6 border border-slate-200 shadow-2xs max-w-md mx-auto">
        <ForgotPasswordForm
          initialEmail={emailInput}
          onBack={() => {
            setAuthMode('login');
            setAuthError('');
          }}
        />
      </div>
    );
  }

  return (
        <div className="bg-white rounded-2xl p-5 md:p-6 border border-slate-200 shadow-2xs max-w-md mx-auto space-y-4">

          <div className="flex gap-2 bg-slate-100 p-1 rounded-xl">
            <button
              type="button"
              onClick={() => {
                setAuthMode('login');
                setAuthError('');
              }}
              className={`flex-1 py-2 rounded-lg text-xs font-bold cursor-pointer ${
                authMode === 'login' ? 'bg-white shadow-2xs text-slate-800' : 'text-slate-500'
              }`}
            >
              Đăng nhập
            </button>
            <button
              type="button"
              onClick={() => {
                setAuthMode('register');
                setAuthError('');
              }}
              className={`flex-1 py-2 rounded-lg text-xs font-bold cursor-pointer ${
                authMode === 'register' ? 'bg-white shadow-2xs text-slate-800' : 'text-slate-500'
              }`}
            >
              Đăng ký
            </button>
          </div>

          <form onSubmit={handleLoginSubmit} className="space-y-4">
            {authMode === 'register' && (
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">
                  Họ và tên Phụ huynh
                </label>
                <input
                  type="text"
                  value={nameInput}
                  placeholder="Ví dụ: Nguyễn Thị Mai"
                  onChange={(e) => setNameInput(e.target.value)}
                  required
                  minLength={2}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 bg-slate-50 text-sm"
                />
              </div>
            )}
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">
                Email Phụ huynh
              </label>
              <input
                type="email"
                value={emailInput}
                onChange={(e) => setEmailInput(e.target.value)}
                required
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 bg-slate-50 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">
                Mật khẩu
              </label>
              <input
                type="password"
                value={passwordInput}
                placeholder={authMode === 'register' ? 'Tối thiểu 10 ký tự' : 'Nhập mật khẩu...'}
                onChange={(e) => setPasswordInput(e.target.value)}
                required
                minLength={authMode === 'register' ? 10 : undefined}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 bg-slate-50 text-sm"
              />
            </div>
            {authMode === 'login' && (
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">
                  Mã xác thực 2 lớp <span className="font-normal text-slate-400">(chỉ cần nếu bạn đã bật TOTP)</span>
                </label>
                <input
                  type="text"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  maxLength={6}
                  value={totpInput}
                  onChange={(e) => setTotpInput(e.target.value.replace(/\D/g, ''))}
                  placeholder="6 số từ ứng dụng Authenticator"
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 bg-slate-50 text-sm font-mono tracking-widest"
                />
              </div>
            )}
            {authMode === 'login' && (
              <div className="text-right -mt-1">
                <button
                  type="button"
                  onClick={() => {
                    setAuthMode('forgot');
                    setAuthError('');
                  }}
                  className="text-xs font-semibold text-blue-600 hover:underline cursor-pointer"
                >
                  Quên mật khẩu?
                </button>
              </div>
            )}
            {authError && (
              <p className="p-2.5 rounded-xl bg-rose-50 border border-rose-200 text-xs font-semibold text-rose-700">
                {authError}
              </p>
            )}
            <button
              type="submit"
              disabled={authLoading}
              className="w-full py-2.5 bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white font-semibold rounded-xl text-sm transition cursor-pointer"
            >
              {authLoading
                ? 'Đang xử lý...'
                : authMode === 'login'
                ? 'Đăng nhập'
                : 'Tạo tài khoản Phụ huynh'}
            </button>
          </form>
        </div>
  );
}
