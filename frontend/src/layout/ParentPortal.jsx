// File: src/ParentPortal.jsx
// Điều hướng giữa các trang của web phụ huynh; trạng thái nằm ở hooks/usePortal.js, khung trang ở layout/PortalShell.jsx.
import { usePortal } from '../hooks/usePortal';
import PortalShell from './PortalShell';
import ActivityPage from '../pages/ActivityPage';
import AuthPage from '../pages/AuthPage';
import DashboardPage from '../pages/DashboardPage';
import DevicesPage from '../pages/DevicesPage';
import LogsPage from '../pages/LogsPage';
import PoliciesPage from '../pages/PoliciesPage';
import RequestsPage from '../pages/RequestsPage';
import TasksPage from '../pages/TasksPage';

const PAGES = {
  '/dashboard': DashboardPage,
  '/requests': RequestsPage,
  '/tasks': TasksPage,
  '/activity': ActivityPage,
  '/policies': PoliciesPage,
  '/logs': LogsPage,
  '/devices/pair': DevicesPage,
};

export default function ParentPortal(props) {
  const portal = usePortal(props);

  if (!portal.isAuthenticated) {
    return (
      <div className="min-h-screen grid lg:grid-cols-2 bg-slate-50 text-slate-800">
        <section className="hidden lg:flex flex-col justify-between p-12 bg-slate-900 text-white">
          <div className="text-lg font-bold">OpenGuard Kids</div>
          <div className="space-y-4 max-w-md">
            <h1 className="text-3xl font-bold leading-snug">Đồng hành cùng con, minh bạch từ đầu</h1>
            <p className="text-sm text-slate-300 leading-relaxed">
              Đặt thời gian dùng máy và lọc web cho con. Con luôn biết phần mềm đang chạy, xem được báo cáo của mình
              và có thể xin thêm giờ khi cần.
            </p>
          </div>
          <p className="text-xs text-slate-400">Chỉ lưu tên miền, tên ứng dụng và thời lượng. Không chụp màn hình, không ghi phím.</p>
        </section>
        <section className="flex items-center justify-center p-5">
          <div className="w-full max-w-md">
            <div className="lg:hidden mb-5 text-center text-lg font-bold text-slate-900">OpenGuard Kids</div>
            <AuthPage {...portal} />
          </div>
        </section>
      </div>
    );
  }

  const Page = PAGES[portal.activeRoute] || DashboardPage;
  return (
    <PortalShell {...portal}>
      <Page {...portal} />
    </PortalShell>
  );
}
