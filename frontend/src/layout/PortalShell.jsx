// File: src/layout/PortalShell.jsx
// Khung trang web phụ huynh: thanh điều hướng ngang, trạng thái thiết bị, menu và thanh tab trên điện thoại.
import { Bell, LogOut, Menu, Shield, X } from 'lucide-react';

const getInitials = (fullName = '') => {
  const parts = fullName.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return 'PH';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
};

function MobileDrawer({
  data, navItems, activeRoute, isAuthenticated, handleSelectRoute, handleLogout, setMobileMenuOpen,
}) {
  return (

      <div className="fixed inset-0 z-50 flex">
        <div
          className="fixed inset-0 bg-slate-900/40 backdrop-blur-xs"
          onClick={() => setMobileMenuOpen(false)}
        />
        <div className="relative w-72 max-w-[82vw] bg-white h-full shadow-2xl flex flex-col justify-between z-10 overflow-y-auto">
          <div>
            <div className="p-4 border-b border-slate-100 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-full bg-blue-100 text-blue-700 font-bold text-xs flex items-center justify-center">
                  {isAuthenticated ? getInitials(data?.parent?.name) : 'KH'}
                </div>
                <div>
                  <div className="font-bold text-xs text-slate-900">
                    {isAuthenticated ? data?.parent?.name : 'Chưa đăng nhập'}
                  </div>
                  <div className="text-[11px] text-slate-400">
                    {isAuthenticated ? data?.parent?.email : 'Vui lòng đăng nhập'}
                  </div>
                </div>
              </div>
              <button
                onClick={() => setMobileMenuOpen(false)}
                className="p-1.5 rounded-lg text-slate-400 hover:bg-slate-100 cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-3 space-y-4">
              {navItems.map((group, gIdx) => (
                <div key={gIdx}>
                  <div className="px-3 mb-1.5 text-[10px] font-bold tracking-wider uppercase text-slate-400">
                    {group.section}
                  </div>
                  <div className="space-y-1">
                    {group.items.map((item) => {
                      const Icon = item.icon;
                      const isActive = activeRoute === item.route;
                      return (
                        <button
                          key={item.route}
                          onClick={() => handleSelectRoute(item.route)}
                          className={`w-full flex items-center justify-between px-3 py-2.5 rounded-xl text-left transition cursor-pointer ${
                            isActive
                              ? 'bg-slate-100 text-slate-900 font-semibold'
                              : 'text-slate-600 hover:bg-slate-50'
                          }`}
                        >
                          <div className="flex items-center gap-3">
                            <div
                              className={`w-8 h-8 rounded-lg ${item.iconBg} ${item.iconColor} flex items-center justify-center shrink-0`}
                            >
                              <Icon className="w-4 h-4" />
                            </div>
                            <div>
                              <div className="text-xs font-bold">{item.label}</div>
                              <div className="text-[10px] text-slate-400">{item.sub}</div>
                            </div>
                          </div>
                          {isAuthenticated && item.badge > 0 && (
                            <span className="bg-rose-500 text-white text-[10px] font-bold px-1.5 py-0.5 rounded-full">
                              {item.badge}
                            </span>
                          )}
                        </button>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="p-4 border-t border-slate-100 space-y-2.5 bg-slate-50/60">
            {isAuthenticated && (
              <>
                <div className="p-3 rounded-xl bg-white border border-slate-200 text-xs">
                  <div className="font-bold text-slate-800 flex items-center gap-1.5">
                    <span
                      className={`w-2 h-2 rounded-full ${
                        data?.child?.device?.isOnline ? 'bg-emerald-500' : 'bg-rose-500'
                      }`}
                    />
                    {data?.child?.device?.name} ({data?.child?.name})
                  </div>
                  <div className="text-[11px] text-slate-400 mt-0.5">
                    Hoạt động: {data?.child?.device?.lastSeen}
                  </div>
                </div>

                <button
                  onClick={handleLogout}
                  className="w-full py-2 px-3 rounded-xl bg-rose-50 text-rose-600 border border-rose-200 text-xs font-bold flex items-center justify-center gap-1.5 cursor-pointer"
                >
                  <LogOut className="w-3.5 h-3.5" /> Đăng xuất
                </button>
              </>
            )}
          </div>
        </div>
      </div>
  );
}

export default function PortalShell({
  children, data, navItems, mobileBottomTabs, activeRoute, isAuthenticated, pendingRequestsList,
  mobileMenuOpen, setMobileMenuOpen, handleSelectRoute, handleLogout,
}) {
  const flatNav = navItems.flatMap((group) => group.items);
  const device = data?.child?.device;

  return (
    <div className="min-h-screen bg-slate-50 text-slate-800 flex flex-col">
      <header className="bg-slate-900 text-white sticky top-0 z-20">
        <div className="max-w-6xl w-full mx-auto px-4 md:px-6 h-14 flex items-center justify-between gap-4">
          <div className="flex items-center gap-2.5 min-w-0">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              className="md:hidden p-2 -ml-2 rounded-lg text-slate-300 hover:bg-slate-800 cursor-pointer"
              aria-label="Mở menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <Shield className="w-5 h-5 text-blue-300 shrink-0" />
            <span className="font-bold text-sm truncate">OpenGuard Kids</span>
          </div>

          <div className="flex items-center gap-2 md:gap-3 shrink-0">
            <button
              type="button"
              onClick={() => handleSelectRoute('/requests')}
              className="relative p-2 rounded-lg text-slate-300 hover:bg-slate-800 cursor-pointer"
              aria-label={`Yêu cầu từ con: ${pendingRequestsList.length} đang chờ`}
            >
              <Bell className="w-5 h-5" />
              {pendingRequestsList.length > 0 && (
                <span className="absolute -top-0.5 -right-0.5 min-w-4 h-4 px-1 rounded-full bg-amber-400 text-slate-900 text-[10px] font-bold flex items-center justify-center">
                  {pendingRequestsList.length}
                </span>
              )}
            </button>
            <div className="hidden sm:flex items-center gap-2">
              <div className="w-8 h-8 rounded-full bg-slate-700 text-white font-bold text-[11px] flex items-center justify-center">
                {getInitials(data?.parent?.name)}
              </div>
              <div className="hidden lg:block leading-tight">
                <div className="font-semibold text-xs">{data?.parent?.name}</div>
                <div className="text-[11px] text-slate-400">{data?.parent?.syncStatus || 'Đã đồng bộ'}</div>
              </div>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="hidden md:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-600 text-slate-200 hover:bg-slate-800 text-xs font-semibold cursor-pointer"
            >
              <LogOut className="w-3.5 h-3.5" /> Đăng xuất
            </button>
          </div>
        </div>

        <nav className="hidden md:block border-t border-slate-800" aria-label="Điều hướng chính">
          <div className="max-w-6xl mx-auto px-4 md:px-6 flex gap-1 overflow-x-auto">
            {flatNav.map((item) => {
              const Icon = item.icon;
              const isActive = activeRoute === item.route;
              return (
                <button
                  key={item.route}
                  type="button"
                  onClick={() => handleSelectRoute(item.route)}
                  aria-current={isActive ? 'page' : undefined}
                  className={`flex items-center gap-2 px-3 py-2.5 text-xs font-semibold whitespace-nowrap border-b-2 cursor-pointer transition-colors ${
                    isActive
                      ? 'border-blue-300 text-white'
                      : 'border-transparent text-slate-400 hover:text-white'
                  }`}
                >
                  <Icon className="w-4 h-4" />
                  {item.label}
                  {item.badge > 0 && (
                    <span className="min-w-4 h-4 px-1 rounded-full bg-amber-400 text-slate-900 text-[10px] font-bold flex items-center justify-center">
                      {item.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </div>
        </nav>
      </header>

      <div className="bg-white border-b border-slate-200">
        <div className="max-w-6xl mx-auto px-4 md:px-6 py-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-500">
          <span>
            Hồ sơ: <strong className="text-slate-800">{data?.child?.name}</strong>
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className={`w-2 h-2 rounded-full ${device?.isOnline ? 'bg-emerald-500' : 'bg-slate-300'}`} />
            {device?.name}: {device?.isOnline ? 'đang trực tuyến' : 'ngoại tuyến'}
          </span>
        </div>
      </div>

      <main className="p-4 md:p-6 pb-24 md:pb-8 max-w-6xl w-full mx-auto space-y-5 flex-1">{children}</main>

      <nav
        className="md:hidden fixed bottom-0 inset-x-0 h-16 bg-white border-t border-slate-200 px-2 flex items-center justify-around z-30"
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
              className={`flex-1 py-1.5 flex flex-col items-center gap-1 relative cursor-pointer ${
                isActive ? 'text-blue-600' : 'text-slate-400'
              }`}
            >
              <Icon className="w-5 h-5" />
              <span className="text-[10px] font-bold">{tab.label}</span>
              {tab.badge > 0 && (
                <span className="absolute top-0.5 right-4 bg-amber-400 text-slate-900 text-[9px] font-bold w-4 h-4 rounded-full flex items-center justify-center">
                  {tab.badge}
                </span>
              )}
            </button>
          );
        })}
        <button
          type="button"
          onClick={() => setMobileMenuOpen(true)}
          className="flex-1 py-1.5 flex flex-col items-center gap-1 text-slate-400 cursor-pointer"
        >
          <Menu className="w-5 h-5" />
          <span className="text-[10px] font-bold">Menu</span>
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
