// File: src/components/security/PasswordRecovery.jsx
// Quên mật khẩu (NC-11a): (1) nhập email để nhận liên kết; (2) trang đặt mật khẩu mới khi mở liên kết trong email.
// Token trong liên kết chỉ nằm trong bộ nhớ trang (đã được xóa khỏi thanh địa chỉ), không lưu localStorage.
// Trình bày theo vertigo/DESIGN.md, giống màn đăng nhập.
import { useEffect, useState } from 'react';
import ogkApi from '../../services/ogkApi';
import { getErrorMessage } from '../../services/api';
import Field from '../ui/Field';
import { buttonClass, errorClass, titleClass } from '../ui/vertigo';

const backButton = (onClick, text = 'Quay lại đăng nhập') => (
  <div className="-ml-2.5">
    <button type="button" onClick={onClick} className={buttonClass('ghost', 'sm')}>
      {text}
    </button>
  </div>
);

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
      <div className="reveal flex flex-col gap-4">
        <h1 className={titleClass}>Kiểm tra hộp thư</h1>
        <p className="text-sm text-ink">{sentMessage}</p>
        <p className="text-xs text-pencil">
          Liên kết dùng được một lần trong 30 phút. Không thấy thư thì xem mục thư rác hoặc gửi lại sau 1 phút.
        </p>
        {backButton(onBack)}
      </div>
    );
  }

  return (
    <div className="reveal flex flex-col gap-6">
      <h1 className={titleClass}>Quên mật khẩu</h1>
      <form onSubmit={submit} className="flex flex-col gap-3">
        <Field
          label="Email đã đăng ký"
          type="email"
          autoComplete="email"
          required
          autoFocus
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        {error && (
          <p role="alert" className={errorClass}>
            {error}
          </p>
        )}
        <button type="submit" disabled={busy || !email.trim()} className={`${buttonClass('primary')} w-full mt-1`}>
          {busy ? 'Đang gửi...' : 'Gửi liên kết'}
        </button>
      </form>
      {backButton(onBack)}
    </div>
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
    return <p className="text-sm text-pencil">Đang kiểm tra liên kết...</p>;
  }

  if (state === 'invalid') {
    return (
      <div className="reveal flex flex-col gap-4">
        <h1 className={titleClass}>Liên kết không dùng được</h1>
        <p className={errorClass}>{error || 'Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn.'}</p>
        <p className="text-xs text-pencil">Xin liên kết mới bằng "Quên mật khẩu?" ở trang đăng nhập.</p>
        {backButton(() => onDone(false), 'Về trang đăng nhập')}
      </div>
    );
  }

  if (state === 'done') {
    return (
      <div className="reveal flex flex-col gap-4">
        <h1 className={titleClass}>Đã đổi mật khẩu</h1>
        <p className="text-sm text-ink">Các phiên đăng nhập cũ đã bị đăng xuất. Đăng nhập lại bằng mật khẩu mới.</p>
        <button type="button" onClick={() => onDone(true)} className={`${buttonClass('primary')} w-full`}>
          Đăng nhập
        </button>
      </div>
    );
  }

  return (
    <div className="reveal flex flex-col gap-6">
      <h1 className={titleClass}>Đặt mật khẩu mới</h1>
      <form onSubmit={submit} className="flex flex-col gap-3">
        <Field
          label="Mật khẩu mới"
          type="password"
          required
          minLength={10}
          autoComplete="new-password"
          autoFocus
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          hint="Tối thiểu 10 ký tự."
        />
        <Field
          label="Nhập lại mật khẩu mới"
          type="password"
          required
          autoComplete="new-password"
          value={confirm}
          onChange={(e) => setConfirm(e.target.value)}
          error={mismatch ? 'Hai mật khẩu chưa khớp.' : ''}
        />
        {requiresTotp && (
          <Field
            label="Mã 6 số trong ứng dụng"
            type="text"
            inputMode="numeric"
            autoComplete="one-time-code"
            required
            maxLength={6}
            value={totp}
            onChange={(e) => setTotp(e.target.value.replace(/\D/g, ''))}
            inputClassName="font-mono tracking-[0.3em] placeholder:font-sans placeholder:tracking-normal"
          />
        )}
        {error && (
          <p role="alert" className={errorClass}>
            {error}
          </p>
        )}
        <button
          type="submit"
          disabled={busy || password.length < 10 || mismatch || !confirm || (requiresTotp && totp.length !== 6)}
          className={`${buttonClass('primary')} w-full mt-1`}
        >
          {busy ? 'Đang lưu...' : 'Đổi mật khẩu'}
        </button>
      </form>
    </div>
  );
}
