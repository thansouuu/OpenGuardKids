// File: src/ParentPortal.jsx
// Điều hướng giữa các trang của web phụ huynh; trạng thái nằm ở hooks/usePortal.js, khung trang ở layout/PortalShell.jsx.
import { usePortal } from '../hooks/usePortal';
import PortalShell from './PortalShell';
import ActivityPage from '../pages/ActivityPage';
import AdminPage from '../pages/AdminPage';
import AuthPage from '../pages/AuthPage';
import AuthLayout from './AuthLayout';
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
// Trang chỉ dành cho vai trò admin; tài khoản phụ huynh gõ tới route này vẫn về Tổng quan
const ADMIN_PAGES = { '/admin': AdminPage };

export default function ParentPortal(props) {
  const portal = usePortal(props);

  if (!portal.isAuthenticated) {
    return (
      <AuthLayout>
        <AuthPage {...portal} />
      </AuthLayout>
    );
  }

  const Page =
    PAGES[portal.activeRoute] || (props.data?.parent?.isAdmin && ADMIN_PAGES[portal.activeRoute]) || DashboardPage;
  return (
    <PortalShell {...portal}>
      <Page {...portal} />
    </PortalShell>
  );
}
