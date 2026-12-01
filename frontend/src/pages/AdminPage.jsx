// File: src/pages/AdminPage.jsx
// Trang của vai trò admin (D5, F5): chỉ số liệu TỔNG HỢP của hệ thống và mở khóa tài khoản bị khóa tạm do nhập sai mật khẩu.
// Không có dữ liệu hoạt động, chính sách hay hồ sơ của trẻ nào (NT2, quyền tối thiểu); backend cũng không trả các dữ liệu đó.
import { useCallback, useEffect, useState } from 'react';
import { RefreshCw, Unlock } from 'lucide-react';
import ogkApi from '../services/ogkApi';
import { getErrorMessage } from '../services/api';
import { buttonClass, captionClass, errorClass, labelClass, titleClass } from '../components/ui/vertigo';

const LOAD_ERROR = 'Không tải được số liệu hệ thống. Kiểm tra kết nối rồi bấm Làm mới.';

const formatUntil = (iso) =>
  new Date(iso).toLocaleString('vi-VN', { hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit' });

function Stat({ label, value }) {
  return (
    <div className="rounded-lg bg-fill/60 px-4 py-3">
      <div className={labelClass}>{label}</div>
      <div className="mt-1 text-2xl font-semibold tabular text-ink">{value ?? '–'}</div>
    </div>
  );
}

export default function AdminPage({ onNotify }) {
  const [overview, setOverview] = useState(null);
  const [error, setError] = useState('');
  const [refreshing, setRefreshing] = useState(false);
  const [unlockingId, setUnlockingId] = useState(null);

  const fetchOverview = useCallback(
    () =>
      ogkApi
        .getAdminOverview()
        .then(({ data }) => {
          setOverview(data);
          setError('');
        })
        .catch((err) => setError(getErrorMessage(err, LOAD_ERROR))),
    []
  );

  useEffect(() => {
    fetchOverview();
  }, [fetchOverview]);

  const handleRefresh = async () => {
    setRefreshing(true);
    await fetchOverview();
    setRefreshing(false);
  };

  const handleUnlock = async (account) => {
    setUnlockingId(account.user_id);
    try {
      await ogkApi.unlockUser(account.user_id);
      onNotify?.(`Đã mở khóa ${account.email}.`, 'success');
      await fetchOverview();
    } catch (err) {
      onNotify?.(getErrorMessage(err, 'Không mở khóa được. Thử lại sau.'), 'error');
    } finally {
      setUnlockingId(null);
    }
  };

  const locked = overview?.locked_accounts || [];

  return (
    <div className="mx-auto w-full max-w-3xl space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className={titleClass}>Quản trị hệ thống</h1>
          <p className={captionClass}>Chỉ số liệu tổng hợp. Trang này không xem được dữ liệu của trẻ nào.</p>
        </div>
        <button type="button" onClick={handleRefresh} disabled={refreshing} className={buttonClass('pill', 'sm')}>
          <RefreshCw className={`size-4 ${refreshing ? 'motion-safe:animate-spin' : ''}`} aria-hidden="true" />
          {refreshing ? 'Đang làm mới...' : 'Làm mới'}
        </button>
      </div>

      {error && (
        <p role="alert" className={`rounded-lg bg-vg-red/10 px-4 py-2 ${errorClass}`}>
          {error}
        </p>
      )}

      <section className="space-y-3" aria-labelledby="admin-stats">
        <h2 id="admin-stats" className={`${labelClass} flex items-center gap-3 after:h-px after:flex-1 after:bg-seam`}>
          Hệ thống
        </h2>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          <Stat label="Tài khoản" value={overview?.users_count} />
          <Stat label="Hồ sơ trẻ" value={overview?.children_count} />
          <Stat label="Thiết bị" value={overview?.devices_count} />
          <Stat label="Đang trực tuyến" value={overview?.devices_online_count} />
        </div>
      </section>

      <section className="space-y-2" aria-labelledby="admin-locked">
        <h2 id="admin-locked" className={`${labelClass} flex items-center gap-3 after:h-px after:flex-1 after:bg-seam`}>
          Tài khoản đang bị khóa tạm
        </h2>
        {overview && locked.length === 0 && (
          <p className={`py-2 ${captionClass}`}>Không có tài khoản nào bị khóa. Tài khoản nhập sai mật khẩu 5 lần sẽ hiện ở đây.</p>
        )}
        {locked.map((account) => (
          <div
            key={account.user_id}
            className="-mx-2 flex min-h-11 items-center justify-between gap-3 rounded-lg p-2 transition-colors hover:bg-fill"
          >
            <div className="min-w-0">
              <div className="truncate text-sm font-medium text-ink">{account.email}</div>
              <div className={`tabular ${captionClass}`}>Khóa đến {formatUntil(account.locked_until)}</div>
            </div>
            <button
              type="button"
              onClick={() => handleUnlock(account)}
              disabled={unlockingId === account.user_id}
              className={buttonClass('pill', 'sm')}
            >
              <Unlock className="size-4" aria-hidden="true" />
              {unlockingId === account.user_id ? 'Đang mở khóa...' : 'Mở khóa'}
            </button>
          </div>
        ))}
      </section>
    </div>
  );
}
