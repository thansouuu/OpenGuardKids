// File: src/components/scheduleUtils.js
// Thứ tự ngày khớp ma trận 7x48 của backend và agent: chỉ số 0 = Thứ 2 ... 6 = Chủ nhật (Python `weekday()`).
export const DAYS = [
  { key: 'MON', label: 'Thứ 2', short: 'T2', isWeekend: false },
  { key: 'TUE', label: 'Thứ 3', short: 'T3', isWeekend: false },
  { key: 'WED', label: 'Thứ 4', short: 'T4', isWeekend: false },
  { key: 'THU', label: 'Thứ 5', short: 'T5', isWeekend: false },
  { key: 'FRI', label: 'Thứ 6', short: 'T6', isWeekend: false },
  { key: 'SAT', label: 'Thứ 7', short: 'T7', isWeekend: true },
  { key: 'SUN', label: 'Chủ nhật', short: 'CN', isWeekend: true },
];

// Tạo lịch mẫu khuyến nghị: true = Cho phép (Xanh), false = Khóa máy (Đỏ)
export const createDefaultWeeklySchedule = () => {
  const schedule = {};
  DAYS.forEach((day) => {
    schedule[day.key] = Array.from({ length: 48 }, (_, slotIdx) => {
      if (day.isWeekend) {
        // Cuối tuần: Mở từ 08:00 (slot 16) đến 21:30 (slot 42)
        return slotIdx >= 16 && slotIdx <= 42;
      }
      // Ngày thường: Mở từ 07:00 - 11:30 (slot 14..22) và 14:00 - 21:00 (slot 28..41)
      return (slotIdx >= 14 && slotIdx <= 22) || (slotIdx >= 28 && slotIdx <= 41);
    });
  });
  return schedule;
};

// { MON: [...], ... } của lưới -> ma trận 7x48 mà `PUT /policy` yêu cầu
export const scheduleToMatrix = (schedule) => DAYS.map((day) => schedule[day.key]);
