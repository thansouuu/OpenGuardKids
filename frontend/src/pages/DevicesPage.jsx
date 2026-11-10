// File: src/pages/DevicesPage.jsx
// Ghép đôi thiết bị và bảo mật tài khoản
import { Link2, RefreshCw } from 'lucide-react';
import TotpSettings from '../components/security/TotpSettings';

export default function DevicesPage({ data, onNotify, onProfileChanged, onGenerateOtp, consentChecked, setConsentChecked, countdown, rawOtpCode, formatCountdown, otpCode }) {
  return (
<>
        <div className="bg-white rounded-2xl p-6 md:p-8 border border-slate-200 shadow-2xs text-center max-w-lg mx-auto space-y-4">
          <div className="w-12 h-12 rounded-2xl bg-blue-50 text-blue-700 flex items-center justify-center mx-auto">
            <Link2 className="w-6 h-6" />
          </div>
          <h2 className="text-lg font-bold text-slate-900">
            Kết nối Thiết bị mới
          </h2>
          <p className="text-xs text-slate-500">
            Hãy nhập mã gồm 8 ký tự bên dưới vào ứng dụng trên máy tính của{' '}
            <strong>{data?.child?.name}</strong>.
          </p>

          <div className="py-4 px-4 bg-slate-50 rounded-2xl border border-slate-200 text-2xl md:text-3xl font-extrabold tracking-widest text-blue-600 font-mono">
            {otpCode.slice(0, 4).split('').join(' ')} -{' '}
            {otpCode.slice(4, 8).split('').join(' ')}
          </div>

          <p className="text-xs font-semibold text-amber-600">
            {!rawOtpCode
              ? 'Tích ô xác nhận bên dưới rồi bấm tạo mã.'
              : countdown > 0
              ? `⏱ Mã dùng 1 lần, có hiệu lực trong: ${formatCountdown(countdown)}`
              : 'Mã đã hết hạn. Tạo mã mới để ghép đôi.'}
          </p>
          <p className="text-xs text-slate-400">
            Đã ghép đôi: {data?.child?.deviceCount || 0} máy.
          </p>

          <label className="flex items-start gap-2.5 p-3 rounded-xl bg-slate-50 border border-slate-200 text-left text-xs text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              checked={consentChecked}
              onChange={(e) => setConsentChecked(e.target.checked)}
              className="w-4 h-4 mt-0.5 accent-blue-600 cursor-pointer shrink-0"
            />
            <span>
              Tôi là phụ huynh/người giám hộ hợp pháp và đồng ý thiết lập công cụ đồng hành trên máy tính của con
              (theo Nghị định 13/2023/NĐ-CP).
            </span>
          </label>

          <button
            disabled={!consentChecked}
            onClick={() => {
              onGenerateOtp(consentChecked);
              setConsentChecked(false); // mỗi mã mới cần xác nhận lại
            }}
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed text-white text-xs font-bold rounded-xl transition cursor-pointer"
          >
            <RefreshCw className="w-4 h-4" /> Tạo mã kết nối mới
          </button>
        </div>
        <div className="max-w-lg mx-auto mt-6">
          <TotpSettings enabled={Boolean(data?.parent?.totpEnabled)} onChanged={onProfileChanged} onNotify={onNotify} />
        </div>
</>
  );
}
