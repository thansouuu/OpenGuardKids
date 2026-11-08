// File: src/components/TotpQr.jsx
// NC-2: vẽ mã QR của otpauth:// ngay trong trình duyệt (thư viện qrcode), khóa TOTP không gửi cho dịch vụ nào khác.
import { useEffect, useState } from 'react';
import QRCode from 'qrcode';

export default function TotpQr({ uri }) {
  const [src, setSrc] = useState(null);

  useEffect(() => {
    let cancelled = false;
    QRCode.toDataURL(uri, { errorCorrectionLevel: 'M', margin: 1, width: 192 })
      .then((url) => !cancelled && setSrc(url))
      .catch(() => !cancelled && setSrc(null));
    return () => {
      cancelled = true;
    };
  }, [uri]);

  if (!src) return null;
  return (
    <img
      src={src}
      width={192}
      height={192}
      alt="Mã QR để thêm tài khoản OpenGuard Kids vào ứng dụng Authenticator"
      className="rounded-lg border border-slate-200 bg-white"
    />
  );
}
