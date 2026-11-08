// File: frontend/src/components/WeeklyScheduleGrid.jsx
import { useState, useEffect, useRef } from 'react';
import {
  Clock,
  Calendar,
  CheckCircle2,
  Lock,
  RotateCcw,
  Sparkles,
  Copy,
} from 'lucide-react';
import { DAYS, createDefaultWeeklySchedule } from './scheduleUtils';

// Khởi tạo 48 khung 30 phút (00:00 -> 23:30)
const TIME_SLOTS = Array.from({ length: 48 }, (_, idx) => {
  const hour = Math.floor(idx / 2)
    .toString()
    .padStart(2, '0');
  const minute = idx % 2 === 0 ? '00' : '30';
  const nextHour = Math.floor((idx + 1) / 2)
    .toString()
    .padStart(2, '0');
  const nextMinute = (idx + 1) % 2 === 0 ? '00' : '30';
  return {
    index: idx,
    start: `${hour}:${minute}`,
    end: idx === 47 ? '24:00' : `${nextHour}:${nextMinute}`,
    label: `${hour}:${minute} - ${idx === 47 ? '24:00' : `${nextHour}:${nextMinute}`}`,
  };
});

// Chuẩn hóa dữ liệu weeklySchedule (hỗ trợ cả Object { MON: [...] } hoặc Array 7x48)
const normalizeSchedule = (rawSchedule) => {
  const fallback = createDefaultWeeklySchedule();
  if (!rawSchedule || typeof rawSchedule !== 'object') return fallback;

  const normalized = {};
  DAYS.forEach((day, dIdx) => {
    const sourceRow = Array.isArray(rawSchedule)
      ? rawSchedule[dIdx]
      : rawSchedule[day.key];

    if (Array.isArray(sourceRow) && sourceRow.length === 48) {
      normalized[day.key] = sourceRow.map((val) => Boolean(val));
    } else {
      normalized[day.key] = [...fallback[day.key]];
    }
  });
  return normalized;
};

export default function WeeklyScheduleGrid({
  weekdayLimit = 90,
  weekendLimit = 180,
  weeklySchedule,
  onChange,
}) {
  const [localWeekdayLimit, setLocalWeekdayLimit] = useState(weekdayLimit);
  const [localWeekendLimit, setLocalWeekendLimit] = useState(weekendLimit);
  const [grid, setGrid] = useState(() => normalizeSchedule(weeklySchedule));

  // State phục vụ thao tác kéo chuột tô màu (drag-to-paint)
  const [isDragging, setIsDragging] = useState(false);
  const [paintValue, setPaintValue] = useState(true); // true = Cho phép (Xanh), false = Khóa máy (Đỏ)
  const [brushMode, setBrushMode] = useState('AUTO'); // 'AUTO' | 'ALLOW' | 'LOCK'
  const gridRef = useRef(grid);

  // Dữ liệu từ server đổi (tải lại 10 giây, lưu xong, thiết bị khác sửa) -> đồng bộ, trừ lúc đang kéo chuột tô.
  // Điều chỉnh state ngay khi render thay vì trong effect để không render 2 lần (FE-01).
  const incomingSignature = JSON.stringify([weekdayLimit, weekendLimit, weeklySchedule ?? null]);
  const [syncedSignature, setSyncedSignature] = useState(incomingSignature);
  if (incomingSignature !== syncedSignature && !isDragging) {
    setSyncedSignature(incomingSignature);
    setLocalWeekdayLimit(weekdayLimit);
    setLocalWeekendLimit(weekendLimit);
    setGrid(normalizeSchedule(weeklySchedule));
  }

  useEffect(() => {
    gridRef.current = grid;
  }, [grid]);

  // Kết thúc kéo chuột khi nhả chuột ở bất kỳ đâu trên cửa sổ
  useEffect(() => {
    const handleGlobalMouseUp = () => {
      if (isDragging) {
        setIsDragging(false);
      }
    };
    window.addEventListener('mouseup', handleGlobalMouseUp);
    return () => window.removeEventListener('mouseup', handleGlobalMouseUp);
  }, [isDragging]);

  // Hàm phát sự kiện chuẩn ra ngoài cho ParentPortal / Backend API
  const emitChange = (nextWeekday, nextWeekend, nextGrid, actionLog = '') => {
    if (typeof onChange === 'function') {
      onChange({
        weekdayLimit: nextWeekday,
        weekendLimit: nextWeekend,
        weeklySchedule: nextGrid,
        actionLog,
      });
    }
  };

  // 1. Xử lý kéo thanh trượt Hạn mức Ngày thường (Thứ 2 - Thứ 6)
  const handleWeekdaySliderChange = (e) => {
    const val = Math.round(Number(e.target.value));
    if (!Number.isFinite(val) || val < 1 || val > 1440) return; // bỏ qua ô đang gõ dở / ngoài khoảng
    setLocalWeekdayLimit(val);
    emitChange(
      val,
      localWeekendLimit,
      gridRef.current,
      `Điều chỉnh hạn mức Ngày thường (T2–T6) thành ${val} phút/ngày`
    );
  };

  // 2. Xử lý kéo thanh trượt Hạn mức Cuối tuần (Thứ 7 - Chủ nhật)
  const handleWeekendSliderChange = (e) => {
    const val = Math.round(Number(e.target.value));
    if (!Number.isFinite(val) || val < 1 || val > 1440) return;
    setLocalWeekendLimit(val);
    emitChange(
      localWeekdayLimit,
      val,
      gridRef.current,
      `Điều chỉnh hạn mức Cuối tuần (T7–CN) thành ${val} phút/ngày`
    );
  };

  // 3. Cập nhật 1 ô khi bấm hoặc kéo qua
  const applySlotValue = (dayKey, slotIdx, targetValue) => {
    const currentRow = gridRef.current[dayKey];
    if (currentRow[slotIdx] === targetValue) return;

    const updatedGrid = {
      ...gridRef.current,
      [dayKey]: currentRow.map((val, idx) =>
        idx === slotIdx ? targetValue : val
      ),
    };
    gridRef.current = updatedGrid;
    setGrid(updatedGrid);

    const dayLabel = DAYS.find((d) => d.key === dayKey)?.label || dayKey;
    const slotLabel = TIME_SLOTS[slotIdx]?.label || '';
    emitChange(
      localWeekdayLimit,
      localWeekendLimit,
      updatedGrid,
      `${targetValue ? 'Mở' : 'Khóa'} khung giờ ${slotLabel} (${dayLabel})`
    );
  };

  const handleCellMouseDown = (dayKey, slotIdx) => {
    const currentVal = gridRef.current[dayKey][slotIdx];
    const nextVal =
      brushMode === 'ALLOW'
        ? true
        : brushMode === 'LOCK'
        ? false
        : !currentVal;

    setIsDragging(true);
    setPaintValue(nextVal);
    applySlotValue(dayKey, slotIdx, nextVal);
  };

  const handleCellMouseEnter = (dayKey, slotIdx) => {
    if (!isDragging) return;
    applySlotValue(dayKey, slotIdx, paintValue);
  };

  // 4. Bấm vào tên Thứ để đảo trạng thái hoặc áp dụng nhanh cả ngày
  const handleToggleFullDay = (dayKey) => {
    const currentRow = gridRef.current[dayKey];
    const allowedCount = currentRow.filter(Boolean).length;
    const nextVal = allowedCount < 24; // Nếu đang mở ít hơn nửa ngày thì mở cả ngày, ngược lại khóa cả ngày

    const updatedGrid = {
      ...gridRef.current,
      [dayKey]: Array(48).fill(nextVal),
    };
    gridRef.current = updatedGrid;
    setGrid(updatedGrid);

    const dayLabel = DAYS.find((d) => d.key === dayKey)?.label || dayKey;
    emitChange(
      localWeekdayLimit,
      localWeekendLimit,
      updatedGrid,
      `${nextVal ? 'Cho phép' : 'Khóa'} toàn bộ khung giờ ${dayLabel}`
    );
  };

  // 5. Sao chép lịch Thứ 2 cho toàn bộ Ngày thường (T2 -> T6)
  const handleCopyMondayToWeekdays = () => {
    const mondayRow = [...gridRef.current.MON];
    const updatedGrid = {
      ...gridRef.current,
      TUE: [...mondayRow],
      WED: [...mondayRow],
      THU: [...mondayRow],
      FRI: [...mondayRow],
    };
    gridRef.current = updatedGrid;
    setGrid(updatedGrid);
    emitChange(
      localWeekdayLimit,
      localWeekendLimit,
      updatedGrid,
      'Sao chép khung giờ Thứ 2 áp dụng cho toàn bộ Ngày thường (T2–T6)'
    );
  };

  // 6. Khôi phục lịch mẫu khuyến nghị
  const handleResetDefault = () => {
    const defaultGrid = createDefaultWeeklySchedule();
    gridRef.current = defaultGrid;
    setGrid(defaultGrid);
    emitChange(
      localWeekdayLimit,
      localWeekendLimit,
      defaultGrid,
      'Khôi phục bảng khung giờ 7 ngày về mặc định khuyến nghị'
    );
  };

  const formatHoursAndMinutes = (mins) => {
    const h = Math.floor(mins / 60);
    const m = mins % 60;
    if (h === 0) return `${m} phút`;
    if (m === 0) return `${h} giờ (${mins}p)`;
    return `${h} giờ ${m} phút (${mins}p)`;
  };

  // Thống kê tổng số khung 30 phút đang mở
  const totalAllowedSlots = DAYS.reduce(
    (sum, d) => sum + (grid[d.key]?.filter(Boolean).length || 0),
    0
  );

  return (
    <div className="bg-white rounded-2xl p-5 md:p-6 border border-slate-200 shadow-2xs space-y-6 select-none">
      {/* TIÊU ĐỀ KHỐI */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-blue-50 text-blue-700 text-[11px] font-bold mb-1.5">
            <Sparkles className="w-3.5 h-3.5" /> Mục F1 • Quản lý Thời gian & Lịch trình Tuần
          </div>
          <h3 className="text-lg font-bold text-slate-900">
            Hạn mức Giải trí & Ma trận Khung giờ (7 ngày × 48 khung 30 phút)
          </h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Tách biệt hạn mức Ngày thường / Cuối tuần và kéo chuột trực tiếp trên bảng để chọn khung giờ{' '}
            <strong className="text-emerald-600">Cho phép (Xanh)</strong> hoặc{' '}
            <strong className="text-rose-600">Khóa máy (Đỏ)</strong>.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleCopyMondayToWeekdays}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-200 bg-slate-50 hover:bg-slate-100 text-xs font-semibold text-slate-700 transition cursor-pointer"
            title="Áp dụng khung giờ của Thứ 2 cho Thứ 3, 4, 5, 6"
          >
            <Copy className="w-3.5 h-3.5 text-blue-600" /> Đồng bộ T2 cho T3–T6
          </button>
          <button
            type="button"
            onClick={handleResetDefault}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-600 transition cursor-pointer"
          >
            <RotateCcw className="w-3.5 h-3.5 text-slate-500" /> Đặt lại mặc định
          </button>
        </div>
      </div>

      {/* PHẦN 1: 2 THANH TRƯỢT TÁCH BIỆT (NGÀY THƯỜNG T2-T6 & CUỐI TUẦN T7-CN) */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Thanh trượt 1: Ngày thường (Thứ 2 - Thứ 6) */}
        <div className="p-4 rounded-xl bg-slate-50 border border-slate-200/90 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <div className="w-9 h-9 rounded-xl bg-blue-50 text-blue-600 border border-blue-100 flex items-center justify-center shrink-0">
                <Clock className="w-4 h-4" />
              </div>
              <div>
                <div className="text-xs font-bold text-slate-800">
                  Hạn mức Ngày thường (Thứ 2 – Thứ 6)
                </div>
                <div className="text-[11px] text-slate-400">
                  Ưu tiên tập trung học tập trong tuần
                </div>
              </div>
            </div>
            <span className="px-2.5 py-1 rounded-lg bg-blue-600 text-white text-xs font-extrabold shrink-0">
              {formatHoursAndMinutes(localWeekdayLimit)}
            </span>
          </div>

          <input
            type="range"
            min="15"
            max="240"
            step="15"
            value={Math.min(240, Math.max(15, localWeekdayLimit))}
            onChange={handleWeekdaySliderChange}
            className="w-full accent-blue-600 cursor-pointer"
          />
          <label className="flex flex-wrap items-center gap-2 text-[11px] font-semibold text-slate-600">
            Hoặc nhập số phút chính xác:
            <input
              type="number"
              min="1"
              max="1440"
              step="1"
              value={localWeekdayLimit}
              onChange={handleWeekdaySliderChange}
              className="w-24 px-2 py-1 rounded-lg border border-slate-200 bg-white text-sm font-bold text-slate-800"
            />
            phút (1 đến 1440)
          </label>

          <div className="flex justify-between text-[10px] font-semibold text-slate-400">
            <span>15 phút</span>
            <span>60 phút</span>
            <span>120 phút</span>
            <span>180 phút</span>
            <span>240 phút</span>
          </div>
        </div>

        {/* Thanh trượt 2: Cuối tuần (Thứ 7 - Chủ nhật) */}
        <div className="p-4 rounded-xl bg-amber-50/40 border border-amber-200/80 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <div className="w-9 h-9 rounded-xl bg-amber-100/80 text-amber-700 border border-amber-200 flex items-center justify-center shrink-0">
                <Calendar className="w-4 h-4" />
              </div>
              <div>
                <div className="text-xs font-bold text-slate-800">
                  Hạn mức Cuối tuần (Thứ 7 – Chủ nhật)
                </div>
                <div className="text-[11px] text-slate-500">
                  Thư giãn cuối tuần cùng gia đình
                </div>
              </div>
            </div>
            <span className="px-2.5 py-1 rounded-lg bg-amber-500 text-white text-xs font-extrabold shrink-0">
              {formatHoursAndMinutes(localWeekendLimit)}
            </span>
          </div>

          <input
            type="range"
            min="15"
            max="360"
            step="15"
            value={Math.min(360, Math.max(15, localWeekendLimit))}
            onChange={handleWeekendSliderChange}
            className="w-full accent-amber-500 cursor-pointer"
          />
          <label className="flex flex-wrap items-center gap-2 text-[11px] font-semibold text-slate-600">
            Hoặc nhập số phút chính xác:
            <input
              type="number"
              min="1"
              max="1440"
              step="1"
              value={localWeekendLimit}
              onChange={handleWeekendSliderChange}
              className="w-24 px-2 py-1 rounded-lg border border-slate-200 bg-white text-sm font-bold text-slate-800"
            />
            phút (1 đến 1440)
          </label>

          <div className="flex justify-between text-[10px] font-semibold text-slate-400">
            <span>15 phút</span>
            <span>90 phút</span>
            <span>180 phút</span>
            <span>270 phút</span>
            <span>360 phút</span>
          </div>
        </div>
      </div>

      {/* PHẦN 2: THANH CÔNG CỤ CHỌN CỌ & CHÚ THÍCH TRẠNG THÁI */}
      <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-bold text-slate-600">Chế độ bấm / kéo chuột:</span>
          <div className="inline-flex rounded-xl bg-slate-100 p-1 gap-1">
            {[
              { id: 'AUTO', label: 'Tự động đảo chiều' },
              { id: 'ALLOW', label: 'Tô vùng Cho phép (Xanh)' },
              { id: 'LOCK', label: 'Tô vùng Khóa máy (Đỏ)' },
            ].map((mode) => (
              <button
                key={mode.id}
                type="button"
                onClick={() => setBrushMode(mode.id)}
                className={`px-2.5 py-1 rounded-lg text-[11px] font-bold transition cursor-pointer ${
                  brushMode === mode.id
                    ? 'bg-white text-slate-900 shadow-2xs'
                    : 'text-slate-500 hover:text-slate-800'
                }`}
              >
                {mode.label}
              </button>
            ))}
          </div>
        </div>

        {/* Chú thích màu sắc */}
        <div className="flex flex-wrap items-center gap-4 text-xs">
          <div className="flex items-center gap-1.5">
            <span className="w-3.5 h-3.5 rounded bg-emerald-500 inline-block shadow-2xs" />
            <span className="font-semibold text-slate-700">
              Cho phép ({ (totalAllowedSlots * 0.5).toFixed(1) }h / tuần)
            </span>
          </div>
          <div className="flex items-center gap-1.5">
            <span className="w-3.5 h-3.5 rounded bg-rose-500 inline-block shadow-2xs" />
            <span className="font-semibold text-slate-700">
              Khóa máy ({ ((336 - totalAllowedSlots) * 0.5).toFixed(1) }h / tuần)
            </span>
          </div>
        </div>
      </div>

      {/* PHẦN 3: BẢNG LƯỚI 7 NGÀY x 48 KHUNG 30 PHÚT */}
      <div className="overflow-x-auto border border-slate-200 rounded-xl bg-slate-50/60 p-3">
        <div className="min-w-[820px]">
          {/* Hàng Header 24 Giờ (Mỗi giờ gồm 2 khung 30 phút) */}
          <div className="grid grid-cols-[110px_1fr] items-end mb-1.5">
            <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400 px-2">
              Ngày / Giờ
            </div>
            <div
              className="grid gap-px"
              style={{ gridTemplateColumns: 'repeat(24, minmax(0, 1fr))' }}
            >
              {Array.from({ length: 24 }, (_, h) => (
                <div
                  key={h}
                  className="text-[10px] font-mono font-bold text-slate-500 text-left pl-0.5 border-l border-slate-200/80"
                >
                  {h.toString().padStart(2, '0')}h
                </div>
              ))}
            </div>
          </div>

          {/* 7 Hàng tương ứng Thứ 2 -> Chủ nhật */}
          <div className="space-y-1.5">
            {DAYS.map((day) => {
              const daySlots = grid[day.key] || [];
              const allowedHours = (daySlots.filter(Boolean).length * 0.5).toFixed(1);

              return (
                <div
                  key={day.key}
                  className="grid grid-cols-[110px_1fr] items-center gap-1"
                >
                  {/* Nhãn Thứ (Bấm vào để bật/tắt nhanh cả ngày) */}
                  <button
                    type="button"
                    onClick={() => handleToggleFullDay(day.key)}
                    title={`Bấm để mở hoặc khóa nhanh toàn bộ ${day.label}`}
                    className={`px-2.5 py-1.5 rounded-lg text-left flex items-center justify-between transition cursor-pointer border ${
                      day.isWeekend
                        ? 'bg-amber-50/90 border-amber-200 text-amber-900 hover:bg-amber-100'
                        : 'bg-white border-slate-200 text-slate-800 hover:bg-slate-100'
                    }`}
                  >
                    <span className="text-xs font-bold">{day.label}</span>
                    <span className="text-[10px] font-semibold text-slate-400">
                      {allowedHours}h
                    </span>
                  </button>

                  {/* 48 Ô (Mỗi ô = 30 phút) */}
                  <div
                    className="grid gap-[2px] bg-slate-200/70 p-[2px] rounded-lg"
                    style={{ gridTemplateColumns: 'repeat(48, minmax(0, 1fr))' }}
                  >
                    {TIME_SLOTS.map((slot) => {
                      const isAllowed = Boolean(daySlots[slot.index]);
                      const isHourStart = slot.index % 2 === 0;

                      return (
                        <div
                          key={slot.index}
                          onMouseDown={() => handleCellMouseDown(day.key, slot.index)}
                          onMouseEnter={() => handleCellMouseEnter(day.key, slot.index)}
                          title={`${day.label} (${slot.label}): ${
                            isAllowed ? 'CHO PHÉP DÙNG MÁY' : 'KHÓA MÁY'
                          }`}
                          className={`h-7 rounded-[3px] transition-colors cursor-pointer ${
                            isAllowed
                              ? 'bg-emerald-500 hover:bg-emerald-400'
                              : 'bg-rose-500 hover:bg-rose-400'
                          } ${isHourStart ? 'ml-[1px]' : ''}`}
                        />
                      );
                    })}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* CHÚ THÍCH HƯỚNG DẪN NHANH CHO PHỤ HUYNH */}
      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500 bg-slate-50 px-3.5 py-2.5 rounded-xl border border-slate-200/80">
        <div className="flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
          <span>
            <strong>Mẹo thao tác nhanh:</strong> Nhấn giữ chuột trái và kéo ngang/dọc để tô nhiều khung 30 phút cùng lúc, hoặc bấm vào tên <strong>Thứ</strong> ở cột trái để mở/khóa cả ngày.
          </span>
        </div>
        <div className="flex items-center gap-1 text-slate-400 font-mono">
          <Lock className="w-3.5 h-3.5" /> 1 ô = 30 phút
        </div>
      </div>
    </div>
  );
}