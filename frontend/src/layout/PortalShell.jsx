// File: src/layout/PortalShell.jsx
// Khung trang web phụ huynh: thanh trên sáng, điều hướng gạch chân xanh ngọc, dòng trạng thái máy của con,
// ngăn kéo menu và thanh tab trên điện thoại.
import { LogOut, Menu, ShieldCheck, X } from 'lucide-react';
import NotificationBell from '../components/notifications/NotificationBell';

const getInitials = (fullName = '') => {
  const parts = fullName.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return 'PH';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
};

function BrandMark() {
  return (
    <span className="flex items-center gap-2 min-w-0">
      <span className="w-8 h-8 rounded-lg bg-blue-600 text-white flex items-center justify-center shrink-0">
        <ShieldCheck className="w-4.5 h-4.5" aria-hidden="true" />
      </span>
      <span className="font-display font-semibold text-base text-slate-900 truncate">OpenGuard Kids</span>
    </span>
  );
}

// "Bé An · máy PC-cua-An đang trực tuyến": một câu thay cho hàng nhãn trạng thái
function DeviceSentence({ data }) {
  const device = data?.child?.device;
  if (!device?.name) {
    return <span>Chưa có máy nào của con được ghép đôi.</span>;
  }
  return (
    <span className="inline-flex items-center gap-2 min-w-0 max-w-full">
      <span
        className={`w-2 h-2 rounded-full shrink-0 ${device.isOnline ? 'bg-blue-500' : 'bg-slate-300'}`}
        aria-hidden="true"
      />
      <span className="truncate">
        <strong className="font-semibold text-slate-800">{data?.child?.name}</strong>
        {' · '}máy {device.name} {device.isOnline ? 'đang trực tuyến' : 'đang ngoại tuyến'}
        {!device.isOnline && device.lastSeen ? `, lần cuối ${device.lastSeen}` : ''}
      </span>
    </span>
  );
}

function MobileDrawer({ data, navItems, activeRoute, isAuthenticated, handleSelectRoute, handleLogout, setMobileMenuOpen }) {
  return (
    <div className="fixed inset-0 z-50 flex" role="dialog" aria-modal="true" aria-label="Menu">
      <div className="fixed inset-0 bg-slate-900/30" onClick={() => setMobileMenuOpen(false)} />
      <div className="relative w-72 max-w-[82vw] bg-white h-full shadow-sm flex flex-col justify-between z-10 overflow-y-auto">
        <div>
          <div className="px-4 h-14 border-b border-slate-200 flex items-center justify-between">
            <BrandMark />
            <button
              type="button"
              onClick={() => setMobileMenuOpen(false)}
              className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 cursor-pointer"
              aria-label="Đóng menu"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          <nav className="p-3 space-y-4" aria-label="Điều hướng">
            {navItems.map((group) => (
              <div key={group.section}>
                <div className="px-3 mb-1 text-xs font-semibold text-slate-500">{group.section}</div>
                <div className="space-y-0.5">
                  {group.items.map((item) => {
                    const Icon = item.icon;
                    const isActive = activeRoute === item.route;
                    return (
                      <button
                        key={item.route}
                        type="button"
                        onClick={() => handleSelectRoute(item.route)}
                        aria-current={isActive ? 'page' : undefined}
                        className={`w-full flex items-center justify-between gap-3 px-3 py-2.5 rounded-lg text-left cursor-pointer ${
                          isActive ? 'bg-blue-50 text-blue-800' : 'text-slate-700 hover:bg-slate-100'
                        }`}
                      >
                        <span className="flex items-center gap-3 min-w-0">
                          <Icon className={`w-4.5 h-4.5 shrink-0 ${isActive ? 'text-blue-600' : 'text-slate-500'}`} />
                          <span className="min-w-0">
                            <span className="block text-sm font-medium truncate">{item.label}</span>
                            <span className="block text-xs text-slate-500 truncate">{item.sub}</span>
                          </span>
                        </span>
                        {isAuthenticated && item.badge > 0 && (
                          <span className="tabular min-w-5 h-5 px-1.5 rounded-full bg-amber-100 text-amber-900 text-xs font-semibold flex items-center justify-center">
                            {item.badge}
                          </span>
                        )}
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
          </nav>
        </div>

        {isAuthenticated && (
          <div className="p-4 border-t border-slate-200 space-y-3">
            <div className="flex items-center gap-3">
              <span className="w-9 h-9 rounded-full bg-slate-100 text-slate-700 font-semibold text-xs flex items-center justify-center shrink-0">
                {getInitials(data?.parent?.name)}
              </span>
              <span className="min-w-0">
                <span className="block text-sm font-medium text-slate-900 truncate">{data?.parent?.name}</span>
                <span className="block text-xs text-slate-500 truncate">{data?.parent?.email}</span>
              </span>
            </div>
            <div className="text-xs text-slate-600">
              <DeviceSentence data={data} />
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="w-full py-2 rounded-lg border border-slate-300 text-slate-700 hover:bg-slate-100 text-sm font-medium flex items-center justify-center gap-2 cursor-pointer"
            >
              <LogOut className="w-4 h-4" /> Đăng xuất
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

export default function PortalShell({
  children, data, navItems, mobileBottomTabs, activeRoute, isAuthenticated,
  mobileMenuOpen, setMobileMenuOpen, handleSelectRoute, handleLogout,
}) {
  const flatNav = navItems.flatMap((group) => group.items);

  return (
    <div className="min-h-screen bg-slate-50 text-slate-800 flex flex-col">
      <a
        href="#noi-dung"
        className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:px-3 focus:py-2 focus:rounded-lg focus:bg-white focus:text-sm"
      >
        Bỏ qua điều hướng
      </a>

      <header className="bg-white border-b border-slate-200 sticky top-0 z-20 print:hidden">
        <div className="max-w-6xl w-full mx-auto px-4 md:px-6 h-14 flex items-center justify-between gap-4">
          <div className="flex items-center gap-2 min-w-0">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              className="md:hidden p-2 -ml-2 rounded-lg text-slate-600 hover:bg-slate-100 cursor-pointer"
              aria-label="Mở menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <BrandMark />
          </div>

          <div className="flex items-center gap-1 md:gap-2 shrink-0">
            <NotificationBell handleSelectRoute={handleSelectRoute} />
            <div className="hidden sm:flex items-center gap-2 pl-2">
              <span className="w-8 h-8 rounded-full bg-slate-100 text-slate-700 font-semibold text-xs flex items-center justify-center">
                {getInitials(data?.parent?.name)}
              </span>
              <span className="hidden lg:block leading-tight">
                <span className="block font-medium text-sm text-slate-900">{data?.parent?.name}</span>
                <span className="block text-xs text-slate-500">{data?.parent?.syncStatus || 'Đã đồng bộ'}</span>
              </span>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="hidden md:inline-flex items-center gap-1.5 ml-1 px-3 py-1.5 rounded-lg text-slate-600 hover:bg-slate-100 text-sm font-medium cursor-pointer"
            >
              <LogOut className="w-4 h-4" /> Đăng xuất
            </button>
          </div>
        </div>

        <nav className="hidden md:block" aria-label="Điều hướng chính">
          <div className="max-w-6xl mx-auto px-4 md:px-6 flex gap-1 overflow-x-auto [scrollbar-width:none]">
            {flatNav.map((item) => {
              const Icon = item.icon;
              const isActive = activeRoute === item.route;
              return (
                <button
                  key={item.route}
                  type="button"
                  onClick={() => handleSelectRoute(item.route)}
                  aria-current={isActive ? 'page' : undefined}
                  className={`flex items-center gap-2 px-3 py-2.5 text-sm whitespace-nowrap border-b-2 cursor-pointer transition-colors ${
                    isActive
                      ? 'border-blue-600 text-blue-800 font-medium'
                      : 'border-transparent text-slate-600 hover:text-slate-900'
                  }`}
                >
                  <Icon className={`w-4 h-4 ${isActive ? 'text-blue-600' : 'text-slate-400'}`} />
                  <span title={item.label}>{item.short || item.label}</span>
                  {item.badge > 0 && (
                    <span className="tabular min-w-5 h-5 px-1.5 rounded-full bg-amber-100 text-amber-900 text-xs font-semibold flex items-center justify-center">
                      {item.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </div>
        </nav>
      </header>

      <div className="border-b border-slate-200 bg-slate-100/60">
        <div className="max-w-6xl mx-auto px-4 md:px-6 py-2 text-sm text-slate-600 flex">
          <DeviceSentence data={data} />
        </div>
      </div>

      <main id="noi-dung" className="p-4 md:p-6 pb-24 md:pb-8 max-w-6xl w-full mx-auto space-y-5 flex-1">
        {children}
      </main>

      <nav
        className="print:hidden md:hidden fixed bottom-0 inset-x-0 h-16 bg-white border-t border-slate-200 px-2 flex items-center justify-around z-30"
        aria-label="Thanh tab"
      >
        {mobileBottomTabs.map((tab) => {
          const Icon = tab.icon;
          const isActive = activeRoute === tab.route;
          return (
            <button
              key={tab.route}
              type="button"
              onClick={() => handleSelectRoute(tab.route)}
              aria-current={isActive ? 'page' : undefined}
              className={`flex-1 py-1.5 flex flex-col items-center gap-1 relative cursor-pointer ${
                isActive ? 'text-blue-700' : 'text-slate-500'
              }`}
            >
              <Icon className="w-5 h-5" />
              <span className="text-xs font-medium">{tab.label}</span>
              {tab.badge > 0 && (
                <span className="tabular absolute top-0 right-4 bg-amber-100 text-amber-900 text-xs font-semibold min-w-5 h-5 px-1 rounded-full flex items-center justify-center">
                  {tab.badge}
                </span>
              )}
            </button>
          );
        })}
        <button
          type="button"
          onClick={() => setMobileMenuOpen(true)}
          className="flex-1 py-1.5 flex flex-col items-center gap-1 text-slate-500 cursor-pointer"
        >
          <Menu className="w-5 h-5" />
          <span className="text-xs font-medium">Thêm</span>
        </button>
      </nav>

      {mobileMenuOpen && (
        <MobileDrawer
          data={data}
          navItems={navItems}
          activeRoute={activeRoute}
          isAuthenticated={isAuthenticated}
          handleSelectRoute={handleSelectRoute}
          handleLogout={handleLogout}
          setMobileMenuOpen={setMobileMenuOpen}
        />
      )}
    </div>
  );
}
