// File: src/services/ogkAdapter.js
// Chuyển dữ liệu thật từ OGK-Server (FastAPI) sang đúng cấu trúc `data` mà ParentPortal đang dùng.

// Tên hiển thị & lý do mặc định cho 6 nhóm danh mục lọc web của backend (F2)
export const CATEGORY_META = {
  inappropriate: { name: 'Nội dung người lớn & cờ bạc', reason: 'Nội dung không phù hợp lứa tuổi' },
  games: { name: 'Trò chơi trực tuyến', reason: 'Tránh mất tập trung trong giờ học' },
  social: { name: 'Mạng xã hội', reason: 'Hạn chế mạng xã hội theo độ tuổi' },
  entertainment: { name: 'Giải trí & phim ảnh', reason: 'Giải trí trong giới hạn thời gian cho phép' },
  doh: { name: 'Tên miền mã hóa lách bộ lọc', reason: 'Ngăn lách bộ lọc an toàn' },
  education: { name: 'Giáo dục & học liệu', reason: 'Phục vụ học tập' },
};

const WEEKDAY_LABELS = ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'];

// Lý do Chặn/Cho phép & trạng thái "Hạn chế" chưa có cột lưu trên backend -> lưu cục bộ theo từng trẻ
const overlayKey = (childId) => `ogk_overlay_child_${childId}`;

export const loadOverlay = (childId) => {
  try {
    return {
      categories: {},
      domains: {},
      replies: {},
      ...JSON.parse(localStorage.getItem(overlayKey(childId)) || '{}'),
    };
  } catch {
    return { categories: {}, domains: {}, replies: {} };
  }
};

export const saveOverlay = (childId, overlay) => {
  localStorage.setItem(overlayKey(childId), JSON.stringify(overlay));
};

// "2026-10-30T07:12:00Z" -> "5 phút trước"
export const timeAgo = (isoOrTs) => {
  if (!isoOrTs) return 'Chưa có dữ liệu';
  const ms = typeof isoOrTs === 'number' ? isoOrTs * 1000 : Date.parse(isoOrTs);
  if (Number.isNaN(ms)) return '';
  const diffSec = Math.max(0, Math.floor((Date.now() - ms) / 1000));
  if (diffSec < 60) return 'Vừa xong';
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)} phút trước`;
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)} giờ trước`;
  if (diffSec < 2 * 86400) return 'Hôm qua';
  return `${Math.floor(diffSec / 86400)} ngày trước`;
};

const formatLogTime = (iso) => {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  const hm = d.toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' });
  const today = new Date();
  if (d.toDateString() === today.toDateString()) return `Hôm nay, ${hm}`;
  return `${d.toLocaleDateString('vi-VN')}, ${hm}`;
};

const isWeekend = (date = new Date()) => date.getDay() === 0 || date.getDay() === 6;

// Giới hạn giải trí áp dụng cho hôm nay (ngày thường / cuối tuần)
export const todayLimitField = () =>
  isWeekend() ? 'weekend_limit_minutes' : 'weekday_limit_minutes';

// UI dùng UNBLOCK_WEB, backend dùng UNBLOCK_DOMAIN
export const toUiRequestType = (t) => (t === 'UNBLOCK_DOMAIN' ? 'UNBLOCK_WEB' : t);
export const toApiRequestType = (t) => (t === 'UNBLOCK_WEB' ? 'UNBLOCK_DOMAIN' : t);

const mapRequest = (r) => {
  const type = toUiRequestType(r.request_type);
  return {
    id: r.id,
    deviceId: r.device_id,
    type,
    title: type === 'TIME_EXTENSION' ? `Xin thêm ${r.subject}` : `Xin mở "${r.subject}"`,
    value: r.subject,
    reason: r.reason,
    createdAt: timeAgo(r.created_at),
    status: r.status,
    parentReply: r.parent_response_note || '',
  };
};

// Quy tắc ứng dụng: nhãn trên giao diện <-> giá trị backend & agent (F2)
const CATEGORY_TO_UI = { GAMES: 'GAME', STUDY: 'EDUCATION', ENTERTAINMENT: 'AGE_ENTERTAINMENT' };
const CATEGORY_TO_API = { GAME: 'GAMES', EDUCATION: 'STUDY', AGE_ENTERTAINMENT: 'ENTERTAINMENT' };
const ACTION_TO_UI = { BLOCK: 'BLOCKED', TIME_LIMIT: 'LIMIT', ALLOW: 'ALLOWED' };
const ACTION_TO_API = { BLOCKED: 'BLOCK', LIMIT: 'TIME_LIMIT', ALLOWED: 'ALLOW' };

const toUiAppRule = (rule) => ({
  id: rule.process_name,
  exeName: rule.process_name,
  appName: rule.app_name || rule.process_name.replace(/\.exe$/i, ''),
  category: CATEGORY_TO_UI[rule.category] || rule.category,
  action: ACTION_TO_UI[rule.action] || rule.action,
  sha256: rule.sha256 || '',
  reason: rule.reason || '',
});

export const toApiAppRule = (rule) => ({
  process_name: rule.exeName,
  sha256: rule.sha256 || '',
  action: ACTION_TO_API[rule.action] || rule.action,
  category: CATEGORY_TO_API[rule.category] || rule.category,
  app_name: rule.appName || '',
  reason: rule.reason || '',
});

const AUDIT_FIELD_LABELS = {
  weekday_limit_minutes: 'Hạn mức ngày thường (phút)',
  weekend_limit_minutes: 'Hạn mức cuối tuần (phút)',
  curfew_enabled: 'Bật giờ giới nghiêm',
  curfew_start: 'Giới nghiêm bắt đầu',
  curfew_end: 'Giới nghiêm kết thúc',
  safesearch_enabled: 'Tìm kiếm an toàn',
  offline_weekday_limit_minutes: 'Giải trí khi mất mạng, ngày thường (phút)',
  offline_weekend_limit_minutes: 'Giải trí khi mất mạng, cuối tuần (phút)',
  break_reminder_minutes: 'Nhắc nghỉ sau (phút)',
  break_length_minutes: 'Thời gian nghỉ (phút)',
  title: 'Nội dung',
  due_in_minutes: 'Hạn sau (phút)',
  remind_before_minutes: 'Nhắc trước (phút)',
  reward_minutes: 'Thưởng (phút)',
  custom_blacklist: 'Tên miền chặn',
  custom_whitelist: 'Tên miền cho phép',
  status: 'Trạng thái',
  note: 'Lời nhắn',
  events_count: 'Số sự kiện',
  unlock_requests_count: 'Số yêu cầu',
};
const AUDIT_HIDDEN_FIELDS = new Set([
  'policy_id', 'child_id', 'version', 'permanent_whitelist_nt6', 'hmac_signature', 'updated_at', 'request_id',
  'request_type', 'subject', 'payload', 'task_id', 'reminder_id',
]);

// Mã trạng thái của máy chủ -> chữ hiển thị
const STATUS_LABELS = {
  PENDING: 'Đang chờ',
  APPROVED: 'Đã duyệt',
  REJECTED: 'Từ chối',
  ASSIGNED: 'Đã giao',
  CLAIMED: 'Con báo đã xong',
  BLOCK: 'Chặn',
  BLOCKED: 'Chặn',
  ALLOW: 'Cho phép',
  ALLOWED: 'Cho phép',
};

const auditValue = (value) => {
  if (value === undefined || value === null || value === '') return '(trống)';
  if (value === true) return 'Bật';
  if (value === false) return 'Tắt';
  if (Array.isArray(value)) return value.length ? value.join(', ') : '(trống)';
  return STATUS_LABELS[value] || String(value);
};

// Giá trị cũ -> mới của 1 dòng nhật ký (NT5). Các trường lớn được tóm tắt thay vì in nguyên JSON.
const auditChanges = (log) => {
  const oldValue = log.old_value && typeof log.old_value === 'object' ? log.old_value : {};
  const newValue = log.new_value && typeof log.new_value === 'object' ? log.new_value : {};
  // Lệnh khẩn không có giá trị cũ thật sự: chỉ hiển thị nội dung lệnh
  if (log.action?.startsWith('URGENT_')) {
    const minutes = newValue.payload?.minutes;
    return [{ label: 'Nội dung lệnh', from: '', to: newValue.payload?.reason || (minutes ? `+${minutes} phút` : newValue.command) }];
  }
  const changes = [];
  [...new Set([...Object.keys(oldValue), ...Object.keys(newValue)])].forEach((key) => {
    if (AUDIT_HIDDEN_FIELDS.has(key)) return;
    const before = oldValue[key];
    const after = newValue[key];
    if (JSON.stringify(before) === JSON.stringify(after)) return;
    if (key === 'weekly_schedule') {
      let slots = 0;
      (after || []).forEach((row, d) => row.forEach((cell, i) => {
        if (before?.[d]?.[i] !== cell) slots += 1;
      }));
      changes.push({ label: 'Lịch tuần 7×48', from: '', to: `đổi ${slots} ô 30 phút` });
    } else if (key === 'active_categories') {
      Object.keys(after || {}).forEach((cat) => {
        if (before?.[cat] !== after[cat]) {
          changes.push({
            label: CATEGORY_META[cat]?.name || cat,
            from: before?.[cat] ? 'Chặn' : 'Cho phép',
            to: after[cat] ? 'Chặn' : 'Cho phép',
          });
        }
      });
    } else if (key === 'app_rules') {
      const names = (rules) => (rules || []).map((r) => `${r.process_name} (${STATUS_LABELS[r.action] || r.action})`);
      changes.push({ label: 'Quy tắc ứng dụng', from: auditValue(names(before)), to: auditValue(names(after)) });
    } else if (key === 'app_budgets') {
      changes.push({ label: 'Ngân sách theo nhóm', from: JSON.stringify(before), to: JSON.stringify(after) });
    } else {
      changes.push({ label: AUDIT_FIELD_LABELS[key] || key, from: auditValue(before), to: auditValue(after) });
    }
  });
  return changes;
};

// Mô tả 1 dòng nhật ký kiểm toán (audit_logs) thành câu tiếng Việt cho trang "Nhật ký thay đổi"
const describeAudit = (log) => {
  const nv = log.new_value || {};
  const ov = log.old_value || {};
  switch (log.action) {
    case 'UPDATE_POLICY': {
      const changes = [];
      if (ov.weekday_limit_minutes !== nv.weekday_limit_minutes)
        changes.push(`giới hạn ngày thường ${nv.weekday_limit_minutes} phút`);
      if (ov.weekend_limit_minutes !== nv.weekend_limit_minutes)
        changes.push(`giới hạn cuối tuần ${nv.weekend_limit_minutes} phút`);
      if (ov.curfew_start !== nv.curfew_start || ov.curfew_end !== nv.curfew_end)
        changes.push(`giờ giới nghiêm ${nv.curfew_start}–${nv.curfew_end}`);
      if (ov.safesearch_enabled !== nv.safesearch_enabled)
        changes.push(`${nv.safesearch_enabled ? 'bật' : 'tắt'} tìm kiếm an toàn`);
      if (JSON.stringify(ov.active_categories) !== JSON.stringify(nv.active_categories))
        changes.push('danh mục lọc web');
      if (JSON.stringify(ov.custom_blacklist) !== JSON.stringify(nv.custom_blacklist))
        changes.push('danh sách tên miền chặn');
      if (JSON.stringify(ov.custom_whitelist) !== JSON.stringify(nv.custom_whitelist))
        changes.push('danh sách tên miền cho phép');
      if (JSON.stringify(ov.weekly_schedule) !== JSON.stringify(nv.weekly_schedule))
        changes.push('lịch tuần 7×48');
      if (JSON.stringify(ov.app_rules) !== JSON.stringify(nv.app_rules))
        changes.push('quy tắc ứng dụng');
      return `Cập nhật chính sách (v${nv.version})${changes.length ? ': ' + changes.join(', ') : ''}`;
    }
    case 'APPROVE_REQUEST':
    case 'REJECT_REQUEST':
      return `${log.action === 'APPROVE_REQUEST' ? 'Đã duyệt' : 'Từ chối'} yêu cầu "${
        nv.subject || ''
      }"${nv.note ? ` — Lý do: "${nv.note}"` : ''}`;
    case 'UPDATE_REQUEST_NOTE':
      return `Sửa lời nhắn cho yêu cầu thành "${nv.note || ''}"`;
    case 'SEND_MESSAGE':
      return 'Gửi lời nhắn khẩn tới máy của con';
    case 'WIPE_CHILD_DATA':
      return 'Xóa toàn bộ dữ liệu hoạt động của con trên máy chủ';
    case 'CREATE_TASK':
      return `Giao nhiệm vụ "${nv.title || ''}"`;
    case 'DELETE_TASK':
      return `Xóa nhiệm vụ "${ov.title || nv.title || ''}"`;
    case 'APPROVE_TASK':
      return `Duyệt nhiệm vụ "${nv.subject || nv.title || ''}"`;
    case 'REJECT_TASK':
      return `Chưa duyệt nhiệm vụ "${nv.subject || nv.title || ''}"`;
    case 'CREATE_REMINDER':
      return `Tạo nhắc nhở "${nv.title || ''}"`;
    case 'DELETE_REMINDER':
      return `Xóa nhắc nhở "${ov.title || nv.title || ''}"`;
    default:
      if (log.action?.startsWith('URGENT_')) {
        const cmd = log.action.replace('URGENT_', '');
        const label = { LOCK_NOW: 'Khóa máy ngay', UNLOCK: 'Mở khóa máy', ADD_TIME: 'Cộng thêm giờ', FOCUS_START: 'Bắt đầu giờ tập trung', FOCUS_STOP: 'Kết thúc giờ tập trung' }[cmd] || 'Lệnh khác';
        return `Lệnh khẩn: ${label}`;
      }
      return 'Thay đổi khác';
  }
};

// Tổng số phút dùng máy theo từng ngày trong 7 ngày gần nhất (từ các sự kiện F3 của báo cáo tuần)
const buildWeeklyUsage = (weekSummary) => {
  // Mục 1.2: server đã tính sẵn 7 ngày (daily_series); chỉ tự cộng từ sự kiện khi server cũ chưa có trường này
  if (Array.isArray(weekSummary?.daily_series) && weekSummary.daily_series.length) {
    return weekSummary.daily_series.map(({ date, minutes }) => {
      const [y, m, d] = date.split('-').map(Number);
      return { day: WEEKDAY_LABELS[new Date(y, m - 1, d).getDay()], minutes: Math.round(minutes) };
    });
  }
  const days = [];
  for (let i = 6; i >= 0; i--) {
    const d = new Date();
    d.setHours(0, 0, 0, 0);
    d.setDate(d.getDate() - i);
    days.push({ start: d.getTime() / 1000, day: WEEKDAY_LABELS[d.getDay()], minutes: 0 });
  }
  (weekSummary?.recent_events_f3 || []).forEach((ev) => {
    if (ev.type !== 'app_start' && ev.type !== 'app_stop') return;
    const bucket = [...days].reverse().find((d) => ev.ts >= d.start);
    if (bucket) bucket.minutes += Math.round(ev.duration_sec / 60);
  });
  return days.map(({ day, minutes }) => ({ day, minutes }));
};

const appCategory = (processName, policy) => {
  const rule = (policy?.app_rules || []).find(
    (r) => r.process_name?.toLowerCase() === processName.toLowerCase()
  );
  if (!rule) return 'SYSTEM';
  if (rule.category === 'STUDY') return 'STUDY';
  return 'ENTERTAINMENT';
};

const toUiWhitelistRule = (rule) => (rule.startsWith('*.') ? rule.slice(1) : rule);

// Dữ liệu rỗng hiển thị khi chưa đăng nhập
export const emptyData = {
  parent: { name: 'Phụ huynh', email: '', role: 'Chưa đăng nhập', isAdmin: false, syncStatus: 'Chưa kết nối' },
  child: {
    id: null,
    name: 'Chưa có hồ sơ',
    age: '',
    device: { name: 'Chưa ghép đôi', isOnline: false, lastSeen: 'Chưa có dữ liệu' },
    screenTime: {
      entertainmentUsedMinutes: 0,
      entertainmentLimitMinutes: 60,
      entertainmentBaseLimitMinutes: 60,
      entertainmentExtraMinutes: 0,
      studyUsedMinutes: 0,
      systemUsedMinutes: 0,
    },
    pendingRequest: null,
  },
  weeklyUsage: [],
  allowedSchedules: [],
  requestsHistory: [],
  appUsageTop: [],
  dnsRecentEvents: [],
  webCategories: [],
  policies: {
    curfewStart: '22:00',
    curfewEnd: '06:00',
    safeSearch: true,
    blockAdultGambling: true,
    blockSocialStudyHours: true,
    whitelistProtected: ['chinhphu.vn', '111.vn', '.edu.vn'],
  },
  policyChangeLogs: [],
  pairing: { otpCode: '', expiresInSeconds: 0 },
};

export function buildDashboardData({ profile, policy, daySummary, weekSummary, audit, pairing }) {
  const child = profile?.children?.[0];
  if (!child) {
    return {
      ...emptyData,
      parent: {
        ...emptyData.parent,
        name: profile?.full_name || '',
        email: profile?.email || '',
        isAdmin: profile?.role === 'admin',
      },
    };
  }
  const overlay = loadOverlay(child.id);
  const devices = (child.devices || []).filter((d) => !d.is_revoked);
  const mainDevice = devices.find((d) => d.is_online) || devices[0];

  const entertainmentSec = devices.reduce((s, d) => s + (d.entertainment_used_sec || 0), 0);
  const studySec = devices.reduce((s, d) => s + (d.study_used_sec || 0), 0);
  // Giới hạn do chính sách đặt (thanh trượt chỉnh số này) và số phút phụ huynh đã cho THÊM hôm nay (lệnh +15 phút, duyệt yêu cầu,
  // thưởng nhiệm vụ). Hiển thị "được dùng" = cả hai cộng lại, nếu không web sẽ không tăng dù máy con đã được cộng giờ.
  const baseLimitMinutes = policy ? policy[todayLimitField()] : 60;
  const extraMinutesToday = Math.max(0, Number(daySummary?.extra_minutes_today) || 0);
  const limitMinutes = baseLimitMinutes + extraMinutesToday;
  const entertainmentUsed = Math.round(entertainmentSec / 60);

  const requestsHistory = (daySummary?.unlock_requests || weekSummary?.unlock_requests || []).map((r) =>
    mapRequest(r)
  );
  const pendingRequest = requestsHistory.find((r) => r.status === 'PENDING') || null;

  const categories = policy?.active_categories || {};
  const webCategories = Object.keys(CATEGORY_META)
    .filter((id) => id in categories)
    .map((id) => {
      const local = overlay.categories[id] || {};
      return {
        id,
        name: CATEGORY_META[id].name,
        status: categories[id] ? 'BLOCK' : 'ALLOW',
        reason: policy?.block_reasons?.categories?.[id] || local.reason || CATEGORY_META[id].reason,
      };
    });

  // Danh sách tên miền: chặn tùy chỉnh + cho phép tùy chỉnh + các lần bị chặn thật từ Agent (F3)
  const dnsMap = new Map();
  const addDns = (domain, action, defaultReason, ruleBy, time) => {
    const key = domain.toLowerCase();
    if (dnsMap.has(key)) return;
    dnsMap.set(key, {
      domain: key,
      time,
      action,
      reason: policy?.block_reasons?.domains?.[key] || overlay.domains[key] || defaultReason,
      ruleBy,
    });
  };
  const policyTime = policy?.updated_at
    ? new Date(policy.updated_at).toLocaleTimeString('vi-VN')
    : '';
  (policy?.custom_blacklist || []).forEach((d) =>
    addDns(d, 'BLOCKED', 'Phụ huynh chặn để đảm bảo an toàn', profile.full_name, policyTime)
  );
  (policy?.custom_whitelist || []).forEach((d) =>
    addDns(d, 'ALLOWED', 'Phụ huynh cho phép phục vụ học tập', profile.full_name, policyTime)
  );
  (daySummary?.recent_events_f3 || [])
    .filter((ev) => ev.type === 'blocked_domain')
    .forEach((ev) =>
      addDns(
        ev.subject,
        'BLOCKED',
        'Bị bộ lọc danh mục chặn',
        'Bộ lọc tự động',
        new Date(ev.ts * 1000).toLocaleTimeString('vi-VN')
      )
    );

  const gamesBudget = policy?.app_budgets?.GAMES;

  return {
    parent: {
      name: profile.full_name,
      email: profile.email,
      totpEnabled: Boolean(profile.totp_enabled),
      role: profile.role === 'admin' ? 'Quản trị' : 'Phụ huynh',
      isAdmin: profile.role === 'admin',
      syncStatus: policy ? `Chính sách v${policy.version}` : 'Đã đồng bộ',
    },
    child: {
      id: child.id,
      name: child.child_name,
      age: child.age_group,
      childViewToken: child.child_view_token,
      device: mainDevice
        ? {
            id: mainDevice.device_id,
            name: mainDevice.device_name,
            isOnline: mainDevice.is_online,
            lastSeen: timeAgo(mainDevice.last_heartbeat_at),
            enforcing: Boolean(mainDevice.enforcing),
          }
        : { ...emptyData.child.device },
      deviceCount: devices.length,
      screenTime: {
        entertainmentUsedMinutes: entertainmentUsed,
        entertainmentLimitMinutes: limitMinutes,
        entertainmentBaseLimitMinutes: baseLimitMinutes,
        entertainmentExtraMinutes: extraMinutesToday,
        studyUsedMinutes: Math.round(studySec / 60),
        systemUsedMinutes: 0,
      },
      pendingRequest,
    },
    weeklyUsage: buildWeeklyUsage(weekSummary),
    allowedSchedules: policy
      ? [
          {
            id: 'sched_study',
            title: 'Phần mềm học tập',
            timeRange: `Không giới hạn, trừ giờ nghiêm ${policy.curfew_start}–${policy.curfew_end}`,
            status: 'Đang mở',
            category: 'STUDY',
          },
          {
            id: 'sched_ent',
            title: 'Giải trí',
            timeRange: `Tối đa ${limitMinutes} phút/ngày`,
            status:
              entertainmentUsed >= limitMinutes
                ? 'Đã hết'
                : limitMinutes - entertainmentUsed <= 15
                ? 'Sắp hết'
                : 'Đang mở',
            category: 'ENTERTAINMENT',
          },
          {
            id: 'sched_game',
            title: 'Trò chơi',
            timeRange: gamesBudget ? `Tối đa ${gamesBudget} phút/ngày` : 'Không giới hạn',
            status: categories.games ? 'Đang đóng' : 'Đang mở',
            category: 'GAME',
          },
        ]
      : [],
    requestsHistory,
    appUsageTop: (daySummary?.top_10_apps || []).map((a) => ({
      name: a.subject,
      title: a.subject,
      category: appCategory(a.subject, policy),
      minutes: Math.round(a.duration_minutes),
    })),
    topDomains: (daySummary?.top_10_domains || []).map((d) => ({ domain: d.subject, queries: d.queries })),
    blockedSummary: {
      total: daySummary?.blocked_summary?.total_blocked ?? 0,
      domains: daySummary?.blocked_summary?.blocked_domains_count ?? 0,
      apps: daySummary?.blocked_summary?.blocked_apps_count ?? 0,
    },
    dnsRecentEvents: [...dnsMap.values()],
    webCategories,
    policies: {
      curfewEnabled: policy ? policy.curfew_enabled !== false : true,
      curfewStart: policy?.curfew_start || '22:00',
      curfewEnd: policy?.curfew_end || '06:00',
      safeSearch: policy ? policy.safesearch_enabled : true,
      blockAdultGambling: Boolean(categories.inappropriate),
      blockSocialStudyHours: Boolean(categories.social),
      weeklyScheduleConfig: policy
        ? {
            weekdayLimit: policy.weekday_limit_minutes,
            weekendLimit: policy.weekend_limit_minutes,
            weeklySchedule: policy.weekly_schedule,
          }
        : null,
      appRules: (policy?.app_rules || []).map(toUiAppRule),
      whitelistProtected: (policy?.permanent_whitelist_nt6 || emptyData.policies.whitelistProtected).map(
        toUiWhitelistRule
      ),
    },
    policyChangeLogs: (audit?.items || []).map((log) => ({
      id: `log_${log.id}`,
      time: formatLogTime(log.timestamp),
      actor: log.actor_name,
      ip: log.ip_address,
      action: describeAudit(log),
      changes: auditChanges(log),
    })),
    pairing: pairing || { otpCode: '', expiresInSeconds: 0 },
  };
}
