// File: src/components/PasswordRecovery.jsx
// NC-11a: Quên mật khẩu (gửi thư chứa liên kết) và Đặt lại mật khẩu (liên kết ?reset_token=... trong thư).
import { useState } from 'react';
import ogkApi from '../services/ogkApi';
import { getErrorMessage } from '../services/api';

const inputCls = 'w-full px-3.5 py-2.5 rounded-xl border border-slate-200 bg-slate-50 text-sm';
const btnCls =
  'w-full py-2.5 bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white font-semibold rounded-xl text-sm transition cursor-pointer';

export function ForgotPasswordForm({ initialEmail, onBack }) {
  const [email, setEmail] = useState(initialEmail || '');
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState('');
  const [error, setError] = useState('');

  const submit = async (e) => {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError('');
    try {
      const { data } = await ogkApi.forgotPassword(email.trim());
      setDone(data?.message || 'Nếu email đã đăng ký, chúng tôi đã gửi liên kết đặt lại mật khẩu.');
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="space-y-4">
      <div>
        <h2 className="text-base font-bold text-slate-900">Quên mật khẩu</h2>
        <p className="text-xs text-slate-500 mt-1">
          Nhập email đã đăng ký. Liên kết đặt lại có hạn 30 phút và chỉ dùng được một lần.
        </p>
      </div>
      <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className={inputCls} placeholder="email@vidu.com" />
      {done && <p className="p-2.5 rounded-xl bg-emerald-50 border border-emerald-200 text-xs font-semibold text-emerald-700">{done}</p>}
      {error && <p className="p-2.5 rounded-xl bg-rose-50 border border-rose-200 text-xs font-semibold text-rose-700">{error}</p>}
      <button type="submit" disabled={busy} className={btnCls}>
        {busy ? 'Đang gửi...' : 'Gửi liên kết đặt lại'}
      </button>
      <button type="button" onClick={onBack} className="w-full text-xs font-semibold text-blue-700 hover:underline cursor-pointer">
        Quay lại đăng nhập
      </button>
    </form>
  );
}

export function ResetPasswordForm({ token, onDone, onBack }) {
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [totp, setTotp] = useState('');
  const [needTotp, setNeedTotp] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const submit = async (e) => {
    e.preventDefault();
    if (busy) return;
    if (password !== confirm) {
      setError('Hai mật khẩu không khớp.');
      return;
    }
    setBusy(true);
    setError('');
    try {
      await ogkApi.resetPassword({ token, new_password: password, ...(totp ? { totp_code: totp } : {}) });
      onDone?.();
    } catch (err) {
      if (err?.response?.status === 401) setNeedTotp(true);
      setError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="space-y-4">
      <div>
        <h2 className="text-base font-bold text-slate-900">Đặt mật khẩu mới</h2>
        <p className="text-xs text-slate-500 mt-1">Sau khi đổi, mọi phiên đăng nhập cũ đều bị đăng xuất.</p>
      </div>
      <input type="password" required minLength={10} value={password} onChange={(e) => setPassword(e.target.value)} className={inputCls} placeholder="Mật khẩu mới, tối thiểu 10 ký tự" autoComplete="new-password" />
      <input type="password" required minLength={10} value={confirm} onChange={(e) => setConfirm(e.target.value)} className={inputCls} placeholder="Nhập lại mật khẩu mới" autoComplete="new-password" />
      {needTotp && (
        <input
          type="text"
          inputMode="numeric"
          autoComplete="one-time-code"
          maxLength={6}
          value={totp}
          onChange={(e) => setTotp(e.target.value.replace(/\D/g, ''))}
          className={`${inputCls} font-mono tracking-widest`}
          placeholder="Mã 6 số từ ứng dụng Authenticator"
        />
      )}
      {error && <p className="p-2.5 rounded-xl bg-rose-50 border border-rose-200 text-xs font-semibold text-rose-700">{error}</p>}
      <button type="submit" disabled={busy} className={btnCls}>
        {busy ? 'Đang lưu...' : 'Đổi mật khẩu'}
      </button>
      <button type="button" onClick={onBack} className="w-full text-xs font-semibold text-blue-700 hover:underline cursor-pointer">
        Quay lại đăng nhập
      </button>
    </form>
  );
}
