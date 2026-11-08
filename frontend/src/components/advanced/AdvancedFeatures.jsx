// File: src/components/AdvancedFeatures.jsx
// Các thẻ của tính năng nâng cao: giờ tập trung (NC-6), xuất báo cáo (NC-3), gợi ý chính sách (NC-8),
// giới hạn ngoại tuyến + nhắc nghỉ mắt (NC-1, NC-4) và biểu đồ theo giờ (mục 1.2).
import { useCallback, useEffect, useState } from 'react';
import { Download, Eye, Lightbulb, Printer, Target, WifiOff } from 'lucide-react';
import ogkApi from '../../services/ogkApi';
import { getErrorMessage } from '../../services/api';
import { Bar } from '../charts/LazyCharts';

// Đọc đồng hồ ngoài thân component (chỉ gọi trong trình xử lý sự kiện / bộ hẹn giờ)
const nowMs = () => Date.now();

const card = 'bg-white rounded-2xl p-5 border border-slate-200 shadow-2xs';
const inputCls =
  'w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500';

// ===== NC-6: Giờ tập trung =====
export function FocusCard({ childId, onNotify, isOnline }) {
  const [reason, setReason] = useState('');
  const [endsAt, setEndsAt] = useState(null);
  const [busy, setBusy] = useState(false);
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    if (!endsAt) return undefined;
    const t = setInterval(() => setNow(nowMs()), 1000);
    return () => clearInterval(t);
  }, [endsAt]);

  const send = async (type, minutes) => {
    if (!childId || busy) return;
    setBusy(true);
    try {
      const payload = type === 'FOCUS_START' ? { minutes, reason: reason.trim() || 'Giờ tập trung học bài' } : {};
      await ogkApi.sendUrgentCommand(childId, { type, payload });
      setEndsAt(type === 'FOCUS_START' ? nowMs() + minutes * 60000 : null);
      onNotify?.(type === 'FOCUS_START' ? `Đã bật giờ tập trung ${minutes} phút.` : 'Đã tắt giờ tập trung.', 'success');
    } catch (err) {
      onNotify?.(getErrorMessage(err), 'error');
    } finally {
      setBusy(false);
    }
  };

  const remainingSec = endsAt ? Math.max(0, Math.round((endsAt - now) / 1000)) : 0;
  const active = remainingSec > 0;

  return (
    <div className={card}>
      <div className="flex items-center gap-2">
        <Target className="w-5 h-5 text-blue-700" />
        <h3 className="font-bold text-slate-900">Giờ tập trung</h3>
      </div>
      <p className="text-xs text-slate-500 mt-1">
        Chỉ mở ứng dụng và trang web học tập trong khoảng thời gian đã chọn. Máy con hiện rõ đang ở giờ tập trung.
      </p>
      {active ? (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-blue-50 border border-blue-200 p-3">
          <span className="text-sm font-semibold text-blue-900">
            Đang tập trung, còn {Math.floor(remainingSec / 60)}:{String(remainingSec % 60).padStart(2, '0')}
          </span>
          <button type="button" disabled={busy} onClick={() => send('FOCUS_STOP')} className="px-3 py-1.5 rounded-lg border border-blue-300 text-blue-800 text-xs font-semibold disabled:opacity-50 cursor-pointer">
            Kết thúc sớm
          </button>
        </div>
      ) : (
        <div className="mt-3 space-y-2">
          <input className={inputCls} maxLength={120} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Lý do hiện cho con (ví dụ: Ôn thi học kỳ)" />
          <div className="flex flex-wrap gap-2">
            {[15, 30, 60].map((m) => (
              <button key={m} type="button" disabled={busy || !isOnline} onClick={() => send('FOCUS_START', m)} className="px-3 py-2 rounded-lg bg-blue-700 text-white text-xs font-semibold disabled:opacity-50 cursor-pointer">
                {m} phút
              </button>
            ))}
          </div>
          {!isOnline && <p className="text-[11px] text-slate-400">Máy con đang ngoại tuyến; lệnh sẽ được gửi khi máy kết nối lại.</p>}
        </div>
      )}
    </div>
  );
}

// ===== NC-3: Xuất báo cáo CSV + In / Lưu PDF =====
export function ReportToolbar({ childId, onNotify }) {
  const [busy, setBusy] = useState(false);
  const download = async (period) => {
    if (!childId || busy) return;
    setBusy(true);
    try {
      const res = await ogkApi.exportReportCsv(childId, period);
      const url = URL.createObjectURL(new Blob([res.data], { type: 'text/csv;charset=utf-8' }));
      const a = document.createElement('a');
      a.href = url;
      a.download = `bao-cao-${period === 'day' ? 'ngay' : 'tuan'}-${new Date().toISOString().slice(0, 10)}.csv`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (err) {
      onNotify?.(getErrorMessage(err, 'Không xuất được báo cáo.'), 'error');
    } finally {
      setBusy(false);
    }
  };
  const btn = 'inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700 disabled:opacity-50 cursor-pointer';
  return (
    <div className="flex flex-wrap gap-2 print:hidden">
      <button type="button" className={btn} disabled={busy} onClick={() => download('day')}>
        <Download className="w-3.5 h-3.5" /> Tải CSV hôm nay
      </button>
      <button type="button" className={btn} disabled={busy} onClick={() => download('week')}>
        <Download className="w-3.5 h-3.5" /> Tải CSV 7 ngày
      </button>
      <button type="button" className={btn} onClick={() => window.print()}>
        <Printer className="w-3.5 h-3.5" /> In / Lưu PDF
      </button>
    </div>
  );
}

// ===== Mục 1.2: Biểu đồ phút dùng máy theo giờ hôm nay =====
export function HourlyUsageCard({ weekSummary }) {
  const series = weekSummary?.hourly_series;
  if (!Array.isArray(series) || !series.length) return null;
  const chart = {
    labels: series.map((s) => `${s.hour}h`),
    datasets: [{ label: 'Phút', data: series.map((s) => Math.round(s.minutes)), backgroundColor: '#4f46e5', borderRadius: 4 }],
  };
  return (
    <div className={card}>
      <h3 className="font-bold text-slate-900">Hôm nay con dùng máy vào giờ nào</h3>
      <p className="text-xs text-slate-500 mt-1">Tổng phút dùng ứng dụng trong từng giờ (giờ máy chủ).</p>
      <div className="mt-4 h-56">
        <Bar
          data={chart}
          options={{ responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true } } }}
        />
      </div>
    </div>
  );
}

// ===== NC-8: Gợi ý chính sách (phụ huynh xác nhận rồi mới áp dụng) =====
export function SuggestionsCard({ childId, onPatchPolicy, onNotify }) {
  const [items, setItems] = useState([]);
  const [confirmId, setConfirmId] = useState(null);
  const [dismissed, setDismissed] = useState([]);

  const load = useCallback(async () => {
    if (!childId) return;
    try {
      const { data } = await ogkApi.getSuggestions(childId);
      setItems(data.items || []);
    } catch {
      /* không hiện thẻ khi lỗi */
    }
  }, [childId]);

  useEffect(() => {
    const t = setTimeout(load, 0);
    return () => clearTimeout(t);
  }, [load]);

  const visible = items.filter((s) => !dismissed.includes(s.id));
  if (!visible.length) return null;

  const apply = (s) => {
    onPatchPolicy?.(s.patch);
    onNotify?.('Đã áp dụng gợi ý vào chính sách.', 'success');
    setConfirmId(null);
    setDismissed((d) => [...d, s.id]);
    setTimeout(load, 1500);
  };

  return (
    <div className={`${card} print:hidden`}>
      <div className="flex items-center gap-2">
        <Lightbulb className="w-5 h-5 text-amber-600" />
        <h3 className="font-bold text-slate-900">Gợi ý điều chỉnh từ dữ liệu 7 ngày</h3>
      </div>
      <ul className="mt-3 space-y-3">
        {visible.map((s) => (
          <li key={s.id} className="rounded-xl border border-amber-200 bg-amber-50/50 p-3">
            <p className="text-sm font-semibold text-slate-900">{s.text}</p>
            <p className="text-xs text-slate-500 mt-0.5">{s.evidence}</p>
            <div className="mt-2 flex flex-wrap gap-2">
              {s.patch && confirmId !== s.id && (
                <button type="button" onClick={() => setConfirmId(s.id)} className="px-3 py-1.5 rounded-lg bg-amber-600 text-white text-xs font-semibold cursor-pointer">
                  Áp dụng
                </button>
              )}
              {s.patch && confirmId === s.id && (
                <>
                  <span className="text-xs text-slate-700 self-center">Chính sách của con sẽ thay đổi ngay. Chắc chắn?</span>
                  <button type="button" onClick={() => apply(s)} className="px-3 py-1.5 rounded-lg bg-amber-600 text-white text-xs font-semibold cursor-pointer">
                    Đồng ý áp dụng
                  </button>
                  <button type="button" onClick={() => setConfirmId(null)} className="px-3 py-1.5 rounded-lg border border-slate-300 text-slate-700 text-xs font-semibold cursor-pointer">
                    Hủy
                  </button>
                </>
              )}
              <button type="button" onClick={() => setDismissed((d) => [...d, s.id])} className="px-3 py-1.5 rounded-lg text-slate-500 text-xs font-semibold hover:bg-white cursor-pointer">
                Bỏ qua
              </button>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

// ===== NC-1 + NC-4: Giới hạn khi mất mạng và nhắc nghỉ mắt =====
const ADV_FIELDS = [
  { key: 'offline_weekday_limit_minutes', label: 'Ngày thường (phút)', min: 0, max: 1440 },
  { key: 'offline_weekend_limit_minutes', label: 'Cuối tuần (phút)', min: 0, max: 1440 },
  { key: 'break_reminder_minutes', label: 'Nhắc nghỉ sau (phút, 0 = tắt)', min: 0, max: 180 },
  { key: 'break_length_minutes', label: 'Nghỉ trong (phút)', min: 1, max: 30 },
];
const ADV_DEFAULTS = {
  offline_weekday_limit_minutes: 30,
  offline_weekend_limit_minutes: 45,
  break_reminder_minutes: 0,
  break_length_minutes: 5,
};

export function AdvancedPolicyCard({ rawPolicy, onPatchPolicy }) {
  const current = Object.fromEntries(ADV_FIELDS.map(({ key }) => [key, rawPolicy?.[key] ?? ADV_DEFAULTS[key]]));
  const [draft, setDraft] = useState(null);
  const values = draft || current;
  const dirty = draft && ADV_FIELDS.some(({ key }) => Number(draft[key]) !== current[key]);
  const invalid = ADV_FIELDS.some(({ key, min, max }) => {
    const v = Number(values[key]);
    return values[key] === '' || !Number.isInteger(v) || v < min || v > max;
  });

  const save = (e) => {
    e.preventDefault();
    if (!dirty || invalid) return;
    onPatchPolicy?.(Object.fromEntries(ADV_FIELDS.map(({ key }) => [key, Number(values[key])])));
    setDraft(null);
  };

  const field = ({ key, label, min, max }) => (
    <label key={key} className="text-xs font-semibold text-slate-600">
      {label}
      <input
        className={inputCls}
        type="number"
        min={min}
        max={max}
        value={values[key]}
        onChange={(e) => setDraft({ ...values, [key]: e.target.value })}
      />
    </label>
  );

  return (
    <form onSubmit={save} className={`${card} space-y-4`}>
      <div className="grid md:grid-cols-2 gap-5">
        <div className="space-y-2">
          <div className="flex items-center gap-2">
            <WifiOff className="w-5 h-5 text-blue-700" />
            <h3 className="font-bold text-slate-900">Khi máy con mất mạng</h3>
          </div>
          <p className="text-xs text-slate-500">Số phút giải trí tối đa máy con tự cho phép khi không liên lạc được với máy chủ.</p>
          <div className="grid grid-cols-2 gap-2">{ADV_FIELDS.slice(0, 2).map(field)}</div>
        </div>
        <div className="space-y-2">
          <div className="flex items-center gap-2">
            <Eye className="w-5 h-5 text-blue-700" />
            <h3 className="font-bold text-slate-900">Nhắc nghỉ mắt</h3>
          </div>
          <p className="text-xs text-slate-500">Dùng máy liên tục quá số phút này thì máy con nhắc nghỉ (quy tắc 20-20-20).</p>
          <div className="grid grid-cols-2 gap-2">{ADV_FIELDS.slice(2).map(field)}</div>
        </div>
      </div>
      <div className="flex items-center justify-end gap-2">
        {invalid && <span className="text-xs text-rose-600">Có ô nhập ngoài khoảng cho phép.</span>}
        {dirty && (
          <button type="button" onClick={() => setDraft(null)} className="px-3 py-2 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700 cursor-pointer">
            Hoàn tác
          </button>
        )}
        <button type="submit" disabled={!dirty || invalid} className="px-4 py-2 rounded-lg bg-blue-700 text-white text-xs font-semibold disabled:opacity-50 cursor-pointer">
          Lưu thiết lập
        </button>
      </div>
    </form>
  );
}
