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
        className="relative p-2 rounded-lg text-slate-600 hover:bg-slate-100 cursor-pointer"
        aria-label={`Thông báo: ${unread} chưa đọc`}
        aria-expanded={open}
      >
        <Bell className="w-5 h-5" />
        {unread > 0 && (
          <span className="absolute -top-0.5 -right-0.5 tabular min-w-5 h-5 px-1 rounded-full bg-amber-100 text-amber-900 text-xs font-semibold ring-2 ring-white flex items-center justify-center">
            {unread > 99 ? '99+' : unread}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 mt-2 w-80 max-w-[calc(100vw-2rem)] bg-white text-slate-800 rounded-xl shadow-xl border border-slate-200 z-40 overflow-hidden">
          <div className="flex items-center justify-between px-4 py-2.5 border-b border-slate-100">
            <span className="text-sm font-bold">Thông báo</span>
            {unread > 0 && (
              <button
                type="button"
                onClick={markAll}
                className="inline-flex items-center gap-1 text-xs font-semibold text-blue-700 hover:underline cursor-pointer"
              >
                <CheckCheck className="w-3.5 h-3.5" /> Đánh dấu đã đọc
              </button>
            )}
          </div>
          <ul className="max-h-96 overflow-y-auto divide-y divide-slate-100">
            {state.items.length === 0 && (
              <li className="px-4 py-6 text-center text-xs text-slate-400">Chưa có thông báo nào.</li>
            )}
            {state.items.map((item) => (
              <li key={item.id}>
                <button
                  type="button"
                  onClick={() => openItem(item)}
                  className={`w-full text-left px-4 py-3 hover:bg-slate-50 cursor-pointer flex gap-2.5 ${item.read ? '' : 'bg-blue-50/50'}`}
                >
                  <span className={`mt-1.5 w-2 h-2 rounded-full shrink-0 ${item.read ? 'bg-transparent' : 'bg-blue-600'}`} />
                  <span className="min-w-0">
                    <span className="block text-xs text-slate-700 leading-snug break-words">{item.message}</span>
                    <span className="block text-xs text-slate-400 mt-0.5">{formatTime(item.created_at)}</span>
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
