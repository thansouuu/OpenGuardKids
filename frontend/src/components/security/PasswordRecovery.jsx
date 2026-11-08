// File: src/components/PasswordRecovery.jsx
// Quên mật khẩu (NC-11a): (1) nhập email để nhận liên kết; (2) trang đặt mật khẩu mới khi mở liên kết trong email.
// Token trong liên kết chỉ nằm trong bộ nhớ trang (đã được xóa khỏi thanh địa chỉ), không lưu localStorage.
import { useEffect, useState } from 'react';
import { KeyRound, MailCheck } from 'lucide-react';
import ogkApi from '../../services/ogkApi';
import { getErrorMessage } from '../../services/api';

const inputClass = 'w-full px-3.5 py-2.5 rounded-xl border border-slate-200 bg-slate-50 text-sm';
const primaryBtn =
  'w-full py-2.5 bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white font-semibold rounded-xl text-sm transition cursor-pointer';
const linkBtn = 'text-xs font-semibold text-blue-600 hover:underline cursor-pointer';

function ErrorBox({ text }) {
  if (!text) return null;
  return <p className="p-2.5 rounded-xl bg-rose-50 border border-rose-200 text-xs font-semibold text-rose-700">{text}</p>;
}

// Bước 1: xin liên kết đặt lại mật khẩu
export function ForgotPasswordForm({ initialEmail = '', onBack }) {
  const [email, setEmail] = useState(initialEmail);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [sentMessage, setSentMessage] = useState('');

  const submit = async (e) => {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError('');
    try {
      const { data } = await ogkApi.forgotPassword({ email: email.trim() });
      setSentMessage(data?.message || 'Nếu email này đã đăng ký, chúng tôi đã gửi liên kết đặt lại mật khẩu.');
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (sentMessage) {
    return (
      <div className="space-y-4 text-left">
        <div className="flex items-center gap-2 text-emerald-700 font-bold text-sm">
          <MailCheck className="w-5 h-5" /> Đã gửi yêu cầu
        </div>
        <p className="text-sm text-slate-600 leading-relaxed">{sentMessage}</p>
        <p className="text-xs text-slate-500">
          Liên kết có hiệu lực 30 phút và chỉ dùng được một lần. Nếu không thấy thư, hãy kiểm tra mục thư rác hoặc thử
          lại sau 1 phút.
        </p>
        <button type="button" onClick={onBack} className={linkBtn}>
          ← Quay lại đăng nhập
        </button>
      </div>
    );
  }

  return (
    <form onSubmit={submit} className="space-y-4 text-left">
      <div className="flex items-center gap-2 font-bold text-sm text-slate-800">
        <KeyRound className="w-5 h-5 text-blue-600" /> Quên mật khẩu
      </div>
      <p className="text-xs text-slate-500">
        Nhập email Phụ huynh đã đăng ký. Chúng tôi sẽ gửi một liên kết để bạn đặt lại mật khẩu.
      </p>
      <div>
        <label className="block text-xs font-semibold text-slate-600 mb-1">Email Phụ huynh</label>
        <input
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
          autoFocus
          className={inputClass}
        />
      </div>
      <ErrorBox text={error} />
      <button type="submit" disabled={busy || !email.trim()} className={primaryBtn}>
        {busy ? 'Đang gửi...' : 'Gửi liên kết đặt lại mật khẩu'}
      </button>
      <button type="button" onClick={onBack} className={linkBtn}>
        ← Quay lại đăng nhập
      </button>
    </form>
  );
}

// Bước 2: mở liên kết trong email -> đặt mật khẩu mới
export function ResetPasswordForm({ token, onDone }) {
  const [state, setState] = useState('checking'); // checking | ready | invalid | done
  const [requiresTotp, setRequiresTotp] = useState(false);
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [totp, setTotp] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    ogkApi
      .checkResetToken(token)
      .then(({ data }) => {
        if (cancelled) return;
        setRequiresTotp(Boolean(data?.requires_totp));
        setState('ready');
      })
      .catch((err) => {
        if (cancelled) return;
        setError(getErrorMessage(err, 'Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn.'));
        setState('invalid');
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

  const mismatch = confirm.length > 0 && password !== confirm;

  const submit = async (e) => {
    e.preventDefault();
    if (busy || password !== confirm) return;
    setBusy(true);
    setError('');
    try {
      await ogkApi.resetPassword({
        token,
        new_password: password,
        ...(requiresTotp ? { totp_code: totp.trim() } : {}),
      });
      setPassword('');
      setConfirm('');
      setState('done');
    } catch (err) {
      const status = err?.response?.status;
      setError(getErrorMessage(err));
      if (status === 400) setState('invalid'); // token hết hạn / đã dùng / bị hủy
    } finally {
      setBusy(false);
    }
  };

  if (state === 'checking') {
    return <p className="text-sm text-slate-500 text-center py-6">Đang kiểm tra liên kết...</p>;
  }

  if (state === 'invalid') {
    return (
      <div className="space-y-4 text-left">
        <ErrorBox text={error || 'Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn.'} />
        <p className="text-xs text-slate-500">Hãy yêu cầu một liên kết mới từ trang đăng nhập (mục "Quên mật khẩu?").</p>
        <button type="button" onClick={() => onDone(false)} className={linkBtn}>
          ← Về trang đăng nhập
        </button>
      </div>
    );
  }

  if (state === 'done') {
    return (
      <div className="space-y-4 text-left">
        <div className="flex items-center gap-2 text-emerald-700 font-bold text-sm">
          <MailCheck className="w-5 h-5" /> Đã đặt lại mật khẩu
        </div>
        <p className="text-sm text-slate-600">
          Mật khẩu mới đã có hiệu lực. Các phiên đăng nhập cũ đã bị đăng xuất. Hãy đăng nhập lại bằng mật khẩu mới.
        </p>
        <button type="button" onClick={() => onDone(true)} className={primaryBtn}>
          Đến trang đăng nhập
        </button>
      </div>
    );
  }

  return (
    <form onSubmit={submit} className="space-y-4 text-left">
      <div className="flex items-center gap-2 font-bold text-sm text-slate-800">
        <KeyRound className="w-5 h-5 text-blue-600" /> Đặt mật khẩu mới
      </div>
      <div>
        <label className="block text-xs font-semibold text-slate-600 mb-1">Mật khẩu mới</label>
        <input
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          placeholder="Tối thiểu 10 ký tự"
          required
          minLength={10}
          autoComplete="new-password"
          autoFocus
          className={inputClass}
        />
      </div>
      <div>
        <label className="block text-xs font-semibold text-slate-600 mb-1">Nhập lại mật khẩu mới</label>
        <input
          type="password"
          value={confirm}
          onChange={(e) => setConfirm(e.target.value)}
          required
          autoComplete="new-password"
          className={`${inputClass} ${mismatch ? 'border-rose-300' : ''}`}
        />
        {mismatch && <p className="text-[11px] text-rose-600 mt-1">Hai mật khẩu chưa khớp.</p>}
      </div>
      {requiresTotp && (
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">
            Mã xác thực 2 lớp <span className="font-normal text-slate-400">(tài khoản này đã bật TOTP)</span>
          </label>
          <input
            type="text"
            inputMode="numeric"
            autoComplete="one-time-code"
            maxLength={6}
            value={totp}
            onChange={(e) => setTotp(e.target.value.replace(/\D/g, ''))}
            placeholder="6 số từ ứng dụng Authenticator"
            required
            className={`${inputClass} font-mono tracking-widest`}
          />
        </div>
      )}
      <ErrorBox text={error} />
      <button
        type="submit"
        disabled={busy || password.length < 10 || mismatch || !confirm || (requiresTotp && totp.length !== 6)}
        className={primaryBtn}
      >
        {busy ? 'Đang lưu...' : 'Đặt lại mật khẩu'}
      </button>
    </form>
  );
}
