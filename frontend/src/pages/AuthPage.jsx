// File: src/pages/AuthPage.jsx
// Đăng nhập / Đăng ký / Quên mật khẩu (NC-11a) / Đặt lại mật khẩu từ liên kết email.
// Trình bày theo vertigo/DESIGN.md: tiêu đề nhỏ, các ô nhập, một nút chính; không lời giới thiệu.
// Mã TOTP chỉ hỏi khi máy chủ báo tài khoản đã bật xác thực 2 lớp (bước thứ hai), không hiện sẵn cho mọi người.
import { useEffect, useState } from 'react';
import { ForgotPasswordForm, ResetPasswordForm } from '../components/security/PasswordRecovery';
import Field from '../components/ui/Field';
import { buttonClass, errorClass, titleClass } from '../components/ui/vertigo';

// Liên kết trong email có dạng /?reset=<token>; đọc một lần rồi xóa khỏi thanh địa chỉ (không để token trong lịch sử)
const readResetTokenFromUrl = () => {
  try {
    return new URLSearchParams(window.location.search).get('reset') || '';
  } catch {
    return '';
  }
};

// Thông báo của máy chủ (app/api/auth.py): thiếu mã -> chuyển sang bước nhập mã; mã sai -> báo lỗi ngay ở ô mã
const isTotpRequired = (msg) => /vui lòng nhập mã TOTP/i.test(msg || '');
const isTotpInvalid = (msg) => /\(TOTP\) không đúng/i.test(msg || '');

export default function AuthPage({
  authMode, setAuthMode, nameInput, setNameInput, emailInput, setEmailInput, passwordInput, setPasswordInput,
  totpInput, setTotpInput, authError, setAuthError, authLoading, handleLoginSubmit,
}) {
  const [resetToken, setResetToken] = useState(readResetTokenFromUrl);
  const [totpStep, setTotpStep] = useState(false);
  const [shaking, setShaking] = useState(false);
  const [seenError, setSeenError] = useState('');

  useEffect(() => {
    if (resetToken) window.history.replaceState(null, '', window.location.pathname);
  }, [resetToken]);

  // Điều chỉnh trạng thái theo lỗi mới ngay khi vẽ (cách React khuyên dùng thay cho setState trong effect)
  if (authError !== seenError) {
    setSeenError(authError);
    if (authError && !isTotpRequired(authError)) setShaking(true);
    if (authMode === 'login' && (isTotpRequired(authError) || isTotpInvalid(authError)) && !totpStep) setTotpStep(true);
  }

  const switchMode = (mode) => {
    setAuthMode(mode);
    setAuthError('');
    setTotpStep(false);
    setTotpInput('');
  };

  if (resetToken) {
    return (
      <ResetPasswordForm
        token={resetToken}
        onDone={() => {
          setResetToken('');
          switchMode('login');
        }}
      />
    );
  }

  if (authMode === 'forgot') {
    return <ForgotPasswordForm initialEmail={emailInput} onBack={() => switchMode('login')} />;
  }

  const isRegister = authMode === 'register';
  const totpError = isTotpInvalid(authError) ? 'Mã xác thực 2 lớp không đúng hoặc đã được dùng.' : '';
  const formError = authError && !isTotpRequired(authError) && !totpError ? authError : '';

  const title = isRegister ? 'Tạo tài khoản phụ huynh' : totpStep ? 'Xác thực 2 lớp' : 'Đăng nhập';
  const submitLabel = authLoading
    ? isRegister
      ? 'Đang tạo tài khoản...'
      : 'Đang đăng nhập...'
    : isRegister
    ? 'Tạo tài khoản'
    : totpStep
    ? 'Xác nhận'
    : 'Đăng nhập';

  return (
    <div className="reveal flex flex-col gap-6">
      <h1 className={titleClass}>{title}</h1>

      {/* Rung ở lớp bọc trong: lớp con trực tiếp của .reveal mà đổi animation sẽ chạy lại hiệu ứng hiện lên */}
      <div>
        <form
          onSubmit={handleLoginSubmit}
          className={`flex flex-col gap-3 ${shaking ? 'shake' : ''}`}
          onAnimationEnd={() => setShaking(false)}
        >
          {totpStep && !isRegister ? (
            <>
              <p className="text-xs text-pencil break-words">{emailInput}</p>
              <Field
                label="Mã 6 số trong ứng dụng"
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
                autoFocus
                required
                maxLength={6}
                pattern="[0-9]{6}"
                value={totpInput}
                onChange={(e) => setTotpInput(e.target.value.replace(/\D/g, ''))}
                error={totpError}
                inputClassName="font-mono tracking-[0.3em] placeholder:font-sans placeholder:tracking-normal"
              />
            </>
          ) : (
            <>
              {isRegister && (
                <Field
                  label="Họ và tên"
                  type="text"
                  autoComplete="name"
                  required
                  minLength={2}
                  value={nameInput}
                  onChange={(e) => setNameInput(e.target.value)}
                />
              )}
              <Field
                label="Email"
                type="email"
                autoComplete="email"
                required
                value={emailInput}
                onChange={(e) => setEmailInput(e.target.value)}
              />
              <Field
                label="Mật khẩu"
                type="password"
                autoComplete={isRegister ? 'new-password' : 'current-password'}
                required
                minLength={isRegister ? 10 : undefined}
                value={passwordInput}
                onChange={(e) => setPasswordInput(e.target.value)}
                hint={isRegister ? 'Tối thiểu 10 ký tự.' : undefined}
              />
            </>
          )}

          {formError && (
            <p role="alert" className={errorClass}>
              {formError}
            </p>
          )}

          <button type="submit" disabled={authLoading} className={`${buttonClass('primary')} w-full mt-1`}>
            {submitLabel}
          </button>
        </form>
      </div>

      <div className="flex flex-col items-start gap-1 -ml-2.5">
        {!isRegister && totpStep && (
          <button type="button" onClick={() => switchMode('login')} className={buttonClass('ghost', 'sm')}>
            Dùng tài khoản khác
          </button>
        )}
        {!isRegister && !totpStep && (
          <>
            <button type="button" onClick={() => switchMode('forgot')} className={buttonClass('ghost', 'sm')}>
              Quên mật khẩu?
            </button>
            <button type="button" onClick={() => switchMode('register')} className={buttonClass('ghost', 'sm')}>
              Tạo tài khoản mới
            </button>
          </>
        )}
        {isRegister && (
          <button type="button" onClick={() => switchMode('login')} className={buttonClass('ghost', 'sm')}>
            Đã có tài khoản? Đăng nhập
          </button>
        )}
      </div>
    </div>
  );
}
