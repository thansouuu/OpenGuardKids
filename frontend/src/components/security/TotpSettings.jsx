// File: src/components/TotpSettings.jsx
// Xác thực 2 lớp TOTP cho tài khoản Phụ huynh (F5, điểm cộng).
// Luồng: Thiết lập (server sinh khóa, CHƯA bật) -> quét QR (NC-2) hoặc nhập khóa vào app Authenticator -> nhập mã 6 số đầu tiên để xác nhận -> bật.
// Tắt: bắt buộc nhập lại mật khẩu và mã hiện tại. Khóa chỉ hiện trong lúc thiết lập, không lưu trong trình duyệt.
import { useState } from 'react';
import { getErrorMessage } from '../../services/api';
import ogkApi from '../../services/ogkApi';
import TotpQr from './TotpQr';

export default function TotpSettings({ enabled, onChanged, onNotify }) {
  const [setup, setSetup] = useState(null); // { totp_secret, totp_uri }
  const [code, setCode] = useState('');
  const [password, setPassword] = useState('');
  const [disabling, setDisabling] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const reset = () => {
    setSetup(null);
    setDisabling(false);
    setCode('');
    setPassword('');
    setError('');
  };

  const call = async (action) => {
    setBusy(true);
    setError('');
    try {
      await action();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const startSetup = () =>
    call(async () => {
      const { data } = await ogkApi.setupTotp();
      setSetup(data);
    });

  const confirmEnable = (e) => {
    e.preventDefault();
    call(async () => {
      await ogkApi.enableTotp({ code: code.trim() });
      onNotify?.('Đã bật xác thực 2 lớp.', 'success');
      reset();
      await onChanged?.();
    });
  };

  const confirmDisable = (e) => {
    e.preventDefault();
    call(async () => {
      await ogkApi.disableTotp({ password, code: code.trim() });
      onNotify?.('Đã tắt xác thực 2 lớp.', 'info');
      reset();
      await onChanged?.();
    });
  };

  return (
    <div className="bg-white rounded-2xl p-5 md:p-6 border border-slate-200 shadow-2xs space-y-3 text-left">
      <div className="flex items-center gap-2">
        <h3 className="font-bold text-sm text-slate-900">Xác thực 2 lớp</h3>
        <span
          className={`ml-auto px-2.5 py-0.5 rounded-full text-xs font-bold border ${
            enabled ? 'bg-emerald-50 text-emerald-700 border-emerald-200' : 'bg-slate-50 text-slate-500 border-slate-200'
          }`}
        >
          {enabled ? 'Đang bật' : 'Chưa bật'}
        </span>
      </div>

      {!enabled && !setup && (
        <button
          type="button"
          disabled={busy}
          onClick={startSetup}
          className="px-3.5 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white text-xs font-bold cursor-pointer"
        >
          Thiết lập xác thực 2 lớp
        </button>
      )}

      {!enabled && setup && (
        <form onSubmit={confirmEnable} className="space-y-2.5 p-3 rounded-xl bg-slate-50 border border-slate-200">
          <p className="text-xs font-semibold text-slate-700">
            Quét mã QR trong ứng dụng xác thực
          </p>
          {setup.totp_uri && <TotpQr uri={setup.totp_uri} />}
          <p className="text-xs text-slate-500">
            Hoặc nhập khóa:
          </p>
          <code className="block p-2 rounded-lg bg-white border border-slate-200 text-xs font-mono break-all select-all">
            {setup.totp_secret}
          </code>
          <p className="text-xs font-semibold text-slate-700">Mã 6 số</p>
          <div className="flex flex-wrap gap-2">
            <input
              type="text"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              pattern="[0-9]{6}"
              required
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))}
              placeholder="123456"
              className="w-32 px-3 py-2 rounded-xl border border-slate-200 bg-white text-sm font-mono tracking-widest"
            />
            <button
              type="submit"
              disabled={busy || code.length !== 6}
              className="px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 disabled:opacity-60 text-white text-xs font-bold cursor-pointer"
            >
              Xác nhận và bật
            </button>
            <button
              type="button"
              onClick={reset}
              className="px-3.5 py-2 rounded-xl bg-white border border-slate-200 text-slate-600 text-xs font-semibold cursor-pointer"
            >
              Hủy
            </button>
          </div>
        </form>
      )}

      {enabled && !disabling && (
        <button
          type="button"
          onClick={() => setDisabling(true)}
          className="px-3.5 py-2 rounded-xl bg-rose-50 hover:bg-rose-100 border border-rose-200 text-rose-700 text-xs font-bold cursor-pointer"
        >
          Tắt xác thực 2 lớp
        </button>
      )}

      {enabled && disabling && (
        <form onSubmit={confirmDisable} className="space-y-2.5 p-3 rounded-xl bg-rose-50 border border-rose-200">
          <p className="text-xs font-semibold text-rose-800">
            Để tắt, hãy nhập lại mật khẩu và mã 6 số hiện tại từ ứng dụng xác thực.
          </p>
          <div className="flex flex-wrap gap-2">
            <input
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Mật khẩu"
              className="flex-1 min-w-[150px] px-3 py-2 rounded-xl border border-slate-200 bg-white text-sm"
            />
            <input
              type="text"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              pattern="[0-9]{6}"
              required
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))}
              placeholder="123456"
              className="w-28 px-3 py-2 rounded-xl border border-slate-200 bg-white text-sm font-mono tracking-widest"
            />
          </div>
          <div className="flex gap-2">
            <button
              type="submit"
              disabled={busy || code.length !== 6 || !password}
              className="h-9 px-3.5 rounded-lg bg-rose-600/10 hover:bg-rose-600/20 text-rose-600 font-medium disabled:opacity-50 text-sm cursor-pointer active:scale-[0.97] transition-[background-color,scale]"
            >
              Xác nhận tắt
            </button>
            <button
              type="button"
              onClick={reset}
              className="px-3.5 py-2 rounded-xl bg-white border border-slate-200 text-slate-600 text-xs font-semibold cursor-pointer"
            >
              Hủy
            </button>
          </div>
        </form>
      )}

      {error && (
        <p className="p-2.5 rounded-xl bg-rose-50 border border-rose-200 text-xs font-semibold text-rose-700">{error}</p>
      )}
    </div>
  );
}
