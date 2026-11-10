// File: src/components/NotificationBell.jsx
// NC-5: chuông thông báo cho phụ huynh (yêu cầu mới, mất kết nối, chỉnh giờ, tắt agent, hết hạn ngoại tuyến, nhiệm vụ).
import { useCallback, useEffect, useRef, useState } from 'react';
import { Bell, CheckCheck } from 'lucide-react';
import ogkApi from '../../services/ogkApi';

const POLL_MS = 30000;

// Thông báo dẫn tới trang liên quan khi bấm
const KIND_ROUTE = {
  CHILD_REQUEST: '/requests',
  TASK_CLAIMED: '/tasks',
  DEVICE_OFFLINE: '/dashboard',
  CLOCK_TAMPER: '/logs',
  AGENT_STOPPED: '/dashboard',
  POLICY_EXPIRED: '/dashboard',
  BYPASS_VPN: '/logs',
  BYPASS_PROXY: '/logs',
  BYPASS_DNS: '/logs',
};

const formatTime = (iso) => {
  if (!iso) return '';
  const d = new Date(iso.endsWith('Z') || iso.includes('+') ? iso : `${iso}Z`);
  return d.toLocaleString('vi-VN', { hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit' });
};

export default function NotificationBell({ handleSelectRoute }) {
  const [open, setOpen] = useState(false);
  const [state, setState] = useState({ unread_count: 0, items: [] });
  const boxRef = useRef(null);

  const load = useCallback(async () => {
    try {
      const { data } = await ogkApi.getNotifications(false);
      setState(data);
    } catch {
      // Lỗi mạng tạm thời: giữ danh sách cũ, lượt sau tải lại
    }
  }, []);

  useEffect(() => {
    const first = setTimeout(load, 0);
    const timer = setInterval(load, POLL_MS);
    return () => {
      clearTimeout(first);
      clearInterval(timer);
    };
  }, [load]);

  useEffect(() => {
    if (!open) return undefined;
    const onDown = (e) => {
      if (boxRef.current && !boxRef.current.contains(e.target)) setOpen(false);
    };
    const onKey = (e) => e.key === 'Escape' && setOpen(false);
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  const openItem = async (item) => {
    setOpen(false);
    if (!item.read) {
      try {
        await ogkApi.markNotificationRead(item.id);
      } catch {
        /* vẫn chuyển trang */
      }
      load();
    }
    handleSelectRoute(KIND_ROUTE[item.kind] || '/dashboard');
  };

  const markAll = async () => {
    try {
      await ogkApi.markAllNotificationsRead();
    } finally {
      load();
    }
  };

  const unread = state.unread_count || 0;
  return (
    <div className="relative" ref={boxRef}>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="relative inline-flex size-8 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-950 transition-colors active:scale-[0.97] cursor-pointer"
        title="Thông báo"
        aria-label={`Thông báo: ${unread} chưa đọc`}
        aria-expanded={open}
      >
        <Bell className="size-4" />
        {unread > 0 && (
          <span className="absolute -top-1 -right-1 tabular min-w-4 h-4 px-1 rounded-md bg-slate-900 text-white text-3xs font-bold ring-2 ring-white flex items-center justify-center">
            {unread > 99 ? '99+' : unread}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 mt-2 w-80 max-w-[calc(100vw-2rem)] origin-top-right bg-white text-slate-950 rounded-lg shadow-md ring-1 ring-slate-950/10 z-40 overflow-hidden">
          <div className="flex items-center justify-between px-3 py-2.5">
            <span className="text-2xs font-bold tracking-[0.14em] uppercase text-slate-500">Thông báo</span>
            {unread > 0 && (
              <button
                type="button"
                onClick={markAll}
                className="inline-flex h-7 items-center gap-1.5 px-2 rounded-lg text-xs text-slate-500 hover:bg-slate-100 hover:text-slate-950 cursor-pointer"
              >
                <CheckCheck className="w-3.5 h-3.5" /> Đánh dấu đã đọc
              </button>
            )}
          </div>
          <ul className="max-h-96 overflow-y-auto px-1 pb-1">
            {state.items.length === 0 && (
              <li className="px-3 py-6 text-center text-xs text-slate-500">Chưa có thông báo nào. Yêu cầu của con và cảnh báo từ máy con sẽ hiện ở đây.</li>
            )}
            {state.items.map((item) => (
              <li key={item.id}>
                <button
                  type="button"
                  onClick={() => openItem(item)}
                  className="w-full text-left px-2 py-2.5 rounded-lg hover:bg-slate-100 cursor-pointer flex gap-2.5 transition-colors"
                >
                  <span className={`mt-1.5 size-2 rounded-full shrink-0 ${item.read ? 'bg-transparent' : 'bg-slate-900'}`} />
                  <span className="min-w-0">
                    <span className={`block text-sm leading-snug break-words ${item.read ? 'text-slate-500' : 'text-slate-950'}`}>{item.message}</span>
                    <span className="tabular block text-xs text-slate-500 mt-0.5">{formatTime(item.created_at)}</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
