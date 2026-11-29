// File: src/pages/TasksPage.jsx
// Lời nhắn khẩn, NC-7 (nhiệm vụ + thưởng giờ) và NC-4 (nhắc nhở hạn chót) của phụ huynh.
import { useCallback, useEffect, useState } from 'react';
import { AlarmClock, Check, ClipboardList, Megaphone, Plus, Send, Trash2, X } from 'lucide-react';
import ogkApi from '../services/ogkApi';
import { getErrorMessage } from '../services/api';

const POLL_MS = 15000;

const TASK_STATUS = {
  ASSIGNED: { label: 'Đang làm', cls: 'bg-slate-100 text-slate-600' },
  CLAIMED: { label: 'Con báo đã xong', cls: 'bg-amber-100 text-amber-800' },
  APPROVED: { label: 'Đã thưởng', cls: 'bg-emerald-100 text-emerald-700' },
  REJECTED: { label: 'Chưa đạt', cls: 'bg-rose-100 text-rose-700' },
};

const inputCls =
  'w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500';

const formatDue = (ts) =>
  new Date(ts * 1000).toLocaleString('vi-VN', { hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit' });

function useList(loader, childId, pollMs = POLL_MS) {
  const [items, setItems] = useState([]);
  const [loaded, setLoaded] = useState(false);
  const reload = useCallback(async () => {
    if (!childId) return;
    try {
      const { data } = await loader(childId);
      setItems(data.items || []);
    } catch {
      /* giữ danh sách cũ */
    } finally {
      setLoaded(true);
    }
  }, [loader, childId]);
  useEffect(() => {
    const first = setTimeout(reload, 0);
    const timer = setInterval(reload, pollMs);
    return () => {
      clearTimeout(first);
      clearInterval(timer);
    };
  }, [reload, pollMs]);
  return [items, reload, loaded];
}

const REPLY_LABELS = { READ: 'Con đã đọc', ON_IT: 'Con làm ngay', NEED_TALK: 'Con cần nói chuyện' };

const messageStatus = (m) => {
  if (m.read_at) {
    const cls = m.reply_code === 'NEED_TALK' ? 'bg-amber-100 text-amber-800' : 'bg-emerald-100 text-emerald-700';
    return { label: REPLY_LABELS[m.reply_code] || 'Con đã đọc', cls };
  }
  return m.delivered_at
    ? { label: 'Đã tới máy, chờ con đọc', cls: 'bg-blue-50 text-blue-700' }
    : { label: 'Chưa tới máy con', cls: 'bg-slate-100 text-slate-600' };
};

function MessagesSection({ childId, onNotify }) {
  // Làm mới nhanh hơn các mục khác để phụ huynh thấy con đã đọc
  const [messages, reload, loaded] = useList(ogkApi.listMessages, childId, 5000);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);

  const send = async (e) => {
    e.preventDefault();
    if (busy || !text.trim()) return;
    setBusy(true);
    try {
      await ogkApi.sendMessage(childId, { text: text.trim() });
      setText('');
      onNotify?.('Đã gửi lời nhắn. Máy con đang tắt thì sẽ nhận khi bật lại.', 'success');
      reload();
    } catch (err) {
      onNotify?.(getErrorMessage(err), 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="bg-white rounded-2xl border border-slate-200 p-5 space-y-4">
      <div className="flex items-center gap-2">
        <Megaphone className="w-5 h-5 text-blue-700" />
        <h2 className="font-bold text-slate-900">Lời nhắn khẩn</h2>
      </div>
      <p className="text-xs text-slate-500">
        Lời nhắn hiện lên trên máy con và ở đó cho đến khi con bấm trả lời. Chỉ gửi chữ, không nghe hay nhìn được gì từ máy con.
      </p>
      <form onSubmit={send} className="grid sm:grid-cols-[1fr_auto] gap-2 items-end">
        <label className="text-xs font-semibold text-slate-600">
          Nội dung
          <input className={inputCls} value={text} maxLength={300} onChange={(e) => setText(e.target.value)} placeholder="Ví dụ: Xuống ăn cơm nhé con" />
        </label>
        <button type="submit" disabled={busy || !text.trim()} className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-lg bg-blue-700 text-white text-sm font-semibold disabled:opacity-50 cursor-pointer">
          <Send className="w-4 h-4" /> Gửi ngay
        </button>
      </form>
      <ul className="divide-y divide-slate-100">
        {loaded && messages.length === 0 && <li className="py-4 text-center text-xs text-slate-400">Chưa gửi lời nhắn nào.</li>}
        {messages.map((m) => {
          const st = messageStatus(m);
          return (
            <li key={m.id} className="py-2.5 flex items-center gap-3">
              <div className="min-w-0 flex-1">
                <div className="text-sm text-slate-800 break-words">{m.text}</div>
                <div className="text-[11px] text-slate-400">Gửi lúc {formatDue(m.created_ts)}</div>
              </div>
              <span className={`text-[11px] font-semibold px-2 py-0.5 rounded-full shrink-0 ${st.cls}`}>{st.label}</span>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function TasksSection({ childId, onNotify }) {
  const [tasks, reload, loaded] = useList(ogkApi.listTasks, childId);
  const [title, setTitle] = useState('');
  const [reward, setReward] = useState(15);
  const [notes, setNotes] = useState({});
  const [busy, setBusy] = useState(false);

  const create = async (e) => {
    e.preventDefault();
    if (busy || !title.trim()) return;
    setBusy(true);
    try {
      await ogkApi.createTask(childId, { title: title.trim(), reward_minutes: Number(reward) });
      setTitle('');
      onNotify?.('Đã giao nhiệm vụ cho con.', 'success');
      reload();
    } catch (err) {
      onNotify?.(getErrorMessage(err), 'error');
    } finally {
      setBusy(false);
    }
  };

  const review = async (task, status) => {
    if (busy) return;
    setBusy(true);
    try {
      await ogkApi.reviewTask(childId, task.id, { status, note: (notes[task.id] || '').trim() });
      onNotify?.(
        status === 'APPROVED' ? `Đã thưởng ${task.reward_minutes} phút cho con.` : 'Đã báo con làm lại.',
        'success'
      );
      setNotes((n) => ({ ...n, [task.id]: '' }));
    } catch (err) {
      onNotify?.(getErrorMessage(err), 'error');
    } finally {
      setBusy(false);
      reload();
    }
  };

  const remove = async (task) => {
    try {
      await ogkApi.deleteTask(childId, task.id);
      reload();
    } catch (err) {
      onNotify?.(getErrorMessage(err), 'error');
    }
  };

  const claimed = tasks.filter((t) => t.status === 'CLAIMED');
  const others = tasks.filter((t) => t.status !== 'CLAIMED');

  return (
    <section className="bg-white rounded-2xl border border-slate-200 p-5 space-y-4">
      <div className="flex items-center gap-2">
        <ClipboardList className="w-5 h-5 text-blue-700" />
        <h2 className="font-bold text-slate-900">Nhiệm vụ thưởng giờ</h2>
      </div>
      <p className="text-xs text-slate-500">
        Con làm xong và bấm "Con đã xong" trên máy. Bố mẹ duyệt thì máy con được cộng thêm số phút giải trí.
      </p>

      <form onSubmit={create} className="grid sm:grid-cols-[1fr_8rem_auto] gap-2 items-end">
        <label className="text-xs font-semibold text-slate-600">
          Nhiệm vụ
          <input className={inputCls} value={title} maxLength={80} onChange={(e) => setTitle(e.target.value)} placeholder="Ví dụ: Dọn phòng, đọc 20 trang sách" />
        </label>
        <label className="text-xs font-semibold text-slate-600">
          Thưởng (phút)
          <input className={inputCls} type="number" min={1} max={120} value={reward} onChange={(e) => setReward(e.target.value)} />
        </label>
        <button
          type="submit"
          disabled={busy || !title.trim()}
          className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-lg bg-blue-700 text-white text-sm font-semibold disabled:opacity-50 cursor-pointer"
        >
          <Plus className="w-4 h-4" /> Giao
        </button>
      </form>

      {claimed.length > 0 && (
        <div className="space-y-2">
          <h3 className="text-xs font-bold uppercase tracking-wide text-amber-700">Chờ bố mẹ duyệt ({claimed.length})</h3>
          {claimed.map((t) => (
            <div key={t.id} className="rounded-xl border border-amber-200 bg-amber-50/60 p-3 space-y-2">
              <div className="flex flex-wrap justify-between gap-2">
                <span className="font-semibold text-sm text-slate-900 break-words">{t.title}</span>
                <span className="text-xs font-bold text-amber-800">+{t.reward_minutes} phút</span>
              </div>
              {t.child_note && <p className="text-xs text-slate-600 break-words">Con nhắn: "{t.child_note}"</p>}
              <div className="flex flex-col sm:flex-row gap-2">
                <input
                  className={inputCls}
                  maxLength={500}
                  placeholder="Lời nhắn cho con (không bắt buộc)"
                  value={notes[t.id] || ''}
                  onChange={(e) => setNotes((n) => ({ ...n, [t.id]: e.target.value }))}
                />
                <div className="flex gap-2 shrink-0">
                  <button type="button" disabled={busy} onClick={() => review(t, 'APPROVED')} className="inline-flex items-center gap-1 px-3 py-2 rounded-lg bg-emerald-600 text-white text-xs font-semibold disabled:opacity-50 cursor-pointer">
                    <Check className="w-4 h-4" /> Duyệt & thưởng
                  </button>
                  <button type="button" disabled={busy} onClick={() => review(t, 'REJECTED')} className="inline-flex items-center gap-1 px-3 py-2 rounded-lg border border-rose-300 text-rose-700 text-xs font-semibold disabled:opacity-50 cursor-pointer">
                    <X className="w-4 h-4" /> Chưa đạt
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      <ul className="divide-y divide-slate-100">
        {loaded && others.length === 0 && claimed.length === 0 && (
          <li className="py-4 text-center text-xs text-slate-400">Chưa giao nhiệm vụ nào.</li>
        )}
        {others.map((t) => {
          const st = TASK_STATUS[t.status] || TASK_STATUS.ASSIGNED;
          return (
            <li key={t.id} className="py-2.5 flex items-center gap-3">
              <div className="min-w-0 flex-1">
                <div className="text-sm text-slate-800 break-words">{t.title}</div>
                {t.parent_note && <div className="text-[11px] text-slate-400 break-words">Bố mẹ nhắn: {t.parent_note}</div>}
              </div>
              <span className="text-xs text-slate-500 shrink-0">+{t.reward_minutes}p</span>
              <span className={`text-[11px] font-semibold px-2 py-0.5 rounded-full shrink-0 ${st.cls}`}>{st.label}</span>
              <button type="button" onClick={() => remove(t)} className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 cursor-pointer" aria-label={`Xóa nhiệm vụ ${t.title}`}>
                <Trash2 className="w-4 h-4" />
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function RemindersSection({ childId, onNotify }) {
  const [reminders, reload, loaded] = useList(ogkApi.listReminders, childId);
  const [title, setTitle] = useState('');
  const [dueIn, setDueIn] = useState(30);
  const [busy, setBusy] = useState(false);

  const create = async (e) => {
    e.preventDefault();
    if (busy || !title.trim()) return;
    setBusy(true);
    try {
      await ogkApi.createReminder(childId, { title: title.trim(), due_in_minutes: Number(dueIn) });
      setTitle('');
      onNotify?.('Đã gửi nhắc nhở tới máy của con.', 'success');
      reload();
    } catch (err) {
      onNotify?.(getErrorMessage(err), 'error');
    } finally {
      setBusy(false);
    }
  };

  const remove = async (r) => {
    try {
      await ogkApi.deleteReminder(childId, r.id);
      reload();
    } catch (err) {
      onNotify?.(getErrorMessage(err), 'error');
    }
  };

  return (
    <section className="bg-white rounded-2xl border border-slate-200 p-5 space-y-4">
      <div className="flex items-center gap-2">
        <AlarmClock className="w-5 h-5 text-blue-700" />
        <h2 className="font-bold text-slate-900">Nhắc nhở hạn chót</h2>
      </div>
      <p className="text-xs text-slate-500">Máy con hiện đếm ngược và nhắc trước 10, 5 và 1 phút.</p>
      <form onSubmit={create} className="grid sm:grid-cols-[1fr_9rem_auto] gap-2 items-end">
        <label className="text-xs font-semibold text-slate-600">
          Nội dung
          <input className={inputCls} value={title} maxLength={60} onChange={(e) => setTitle(e.target.value)} placeholder="Ví dụ: Nộp bài Toán" />
        </label>
        <label className="text-xs font-semibold text-slate-600">
          Sau bao lâu (phút)
          <input className={inputCls} type="number" min={1} max={1440} value={dueIn} onChange={(e) => setDueIn(e.target.value)} />
        </label>
        <button type="submit" disabled={busy || !title.trim()} className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-lg bg-blue-700 text-white text-sm font-semibold disabled:opacity-50 cursor-pointer">
          <Plus className="w-4 h-4" /> Thêm
        </button>
      </form>
      <ul className="divide-y divide-slate-100">
        {loaded && reminders.length === 0 && <li className="py-4 text-center text-xs text-slate-400">Không có nhắc nhở nào sắp tới.</li>}
        {reminders.map((r) => (
          <li key={r.id} className="py-2.5 flex items-center gap-3">
            <div className="min-w-0 flex-1 text-sm text-slate-800 break-words">{r.title}</div>
            <span className="text-xs text-slate-500 shrink-0">Hạn {formatDue(r.due_ts)}</span>
            <button type="button" onClick={() => remove(r)} className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 cursor-pointer" aria-label={`Xóa nhắc nhở ${r.title}`}>
              <Trash2 className="w-4 h-4" />
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function TasksPage({ childId, onNotify }) {
  if (!childId) {
    return <p className="text-sm text-slate-500">Hãy ghép đôi máy của con trước khi giao nhiệm vụ.</p>;
  }
  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Lời nhắn, Nhiệm vụ & Nhắc nhở</h1>
        <p className="text-sm text-slate-500">Khuyến khích con tự giác: làm việc nhà để có thêm giờ, và không quên hạn nộp bài.</p>
      </div>
      <MessagesSection childId={childId} onNotify={onNotify} />
      <TasksSection childId={childId} onNotify={onNotify} />
      <RemindersSection childId={childId} onNotify={onNotify} />
    </div>
  );
}
