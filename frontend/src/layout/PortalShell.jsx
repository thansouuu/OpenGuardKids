// File: src/layout/PortalShell.jsx
// Khung web phụ huynh theo vertigo/DESIGN.md: thanh trên không viền (tên ứng dụng bên trái, nút ứng dụng bên phải),
// điều hướng bằng nút "pill" phẳng, trạng thái máy của con là một dòng chú thích, ngăn kéo menu và thanh tab trên điện thoại.
import { LogOut, Menu, ShieldCheck, X } from 'lucide-react';
import NotificationBell from '../components/notifications/NotificationBell';

const getInitials = (fullName = '') => {
  const parts = fullName.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return 'PH';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
};

const LABEL = 'text-2xs font-bold tracking-[0.14em] uppercase text-slate-500';
const GHOST_ICON =
  'inline-flex size-8 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-950 ' +
  'transition-colors duration-150 active:scale-[0.97] cursor-pointer';

// Chip đếm: mực = đang cần Bố/Mẹ xem
function CountChip({ value, className = '' }) {
  if (!value) return null;
  return (
    <span
      className={`tabular inline-flex h-5 min-w-5 items-center justify-center rounded-md bg-slate-900 px-1.5 text-2xs font-semibold text-white ${className}`}
    >
      {value > 99 ? '99+' : value}
    </span>
  );
}

function BrandMark() {
  return (
    <span className="flex items-center gap-2 min-w-0 text-slate-950">
      <ShieldCheck className="size-4 shrink-0" aria-hidden="true" />
      <span className="text-sm font-semibold truncate">OpenGuard Kids</span>
    </span>
  );
}

function Avatar({ name, size = 'size-7 text-3xs' }) {
  return (
    <span
      className={`${size} rounded-full font-bold text-slate-800 flex items-center justify-center shrink-0`}
      style={{ background: 'color-mix(in oklab, #0891b2 35%, var(--color-slate-50))' }}
      aria-hidden="true"
    >
      {getInitials(name)}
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
        className={`size-2 rounded-full shrink-0 ${device.isOnline ? 'bg-slate-900' : 'bg-slate-300'}`}
        aria-hidden="true"
      />
      <span className="truncate">
        <span className="font-medium text-slate-800">{data?.child?.name}</span>
        {' · '}máy {device.name} {device.isOnline ? 'đang trực tuyến' : 'đang ngoại tuyến'}
        {!device.isOnline && device.lastSeen ? `, lần cuối ${device.lastSeen}` : ''}
      </span>
    </span>
  );
}

function MobileDrawer({ data, navItems, activeRoute, isAuthenticated, handleSelectRoute, handleLogout, setMobileMenuOpen }) {
  return (
    <div className="fixed inset-0 z-50 flex" role="dialog" aria-modal="true" aria-label="Menu">
      <div
        className="fixed inset-0"
        style={{ background: 'rgb(0 0 0 / 0.1)', backdropFilter: 'blur(4px)' }}
        onClick={() => setMobileMenuOpen(false)}
      />
      <div className="relative w-72 max-w-[82vw] h-full bg-white ring-1 ring-slate-950/10 flex flex-col justify-between z-10 overflow-y-auto">
        <div>
          <div className="px-4 min-h-16 flex items-center justify-between">
            <BrandMark />
            <button type="button" onClick={() => setMobileMenuOpen(false)} className={GHOST_ICON} aria-label="Đóng menu" title="Đóng menu">
              <X className="size-4" />
            </button>
          </div>

          <nav className="px-2 pb-4 space-y-6" aria-label="Điều hướng">
            {navItems.map((group) => (
              <div key={group.section} className="space-y-1">
                <div className={`px-2 ${LABEL}`}>{group.section}</div>
                {group.items.map((item) => {
                  const Icon = item.icon;
                  const isActive = activeRoute === item.route;
                  return (
                    <button
                      key={item.route}
                      type="button"
                      onClick={() => handleSelectRoute(item.route)}
                      aria-current={isActive ? 'page' : undefined}
                      className={`w-full min-h-11 flex items-center justify-between gap-3 px-2 rounded-lg text-left cursor-pointer transition-colors ${
                        isActive ? 'bg-slate-100 text-slate-950 font-medium' : 'text-slate-700 hover:bg-slate-100'
                      }`}
                    >
                      <span className="flex items-center gap-2.5 min-w-0">
                        <Icon className={`size-4 shrink-0 ${isActive ? 'text-slate-950' : 'text-slate-500'}`} />
                        <span className="text-sm truncate">{item.label}</span>
                      </span>
                      {isAuthenticated && <CountChip value={item.badge} />}
                    </button>
                  );
                })}
              </div>
            ))}
          </nav>
        </div>

        {isAuthenticated && (
          <div className="p-4 bg-slate-100/40 border-t border-slate-200 space-y-3">
            <div className="text-3xs font-bold tracking-[0.14em] uppercase text-slate-500">Đăng nhập với tên</div>
            <div className="flex items-center gap-2.5">
              <Avatar name={data?.parent?.name} />
              <span className="min-w-0">
                <span className="block text-sm font-medium text-slate-950 truncate">{data?.parent?.name}</span>
                <span className="block text-xs text-slate-500 truncate">{data?.parent?.email}</span>
              </span>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="w-full h-9 rounded-lg border border-slate-200 bg-white text-slate-950 hover:bg-slate-100 text-sm font-medium flex items-center justify-center gap-2 cursor-pointer active:scale-[0.97] transition-[background-color,scale]"
            >
              <LogOut className="size-4" /> Đăng xuất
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
    <div className="min-h-dvh text-slate-950 flex flex-col">
      <a
        href="#noi-dung"
        className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:px-3 focus:py-2 focus:rounded-lg focus:bg-white focus:text-sm"
      >
        Bỏ qua điều hướng
      </a>

      <header className="sticky top-0 z-20 bg-[oklch(0.995_0.002_265)]/95 backdrop-blur-sm print:hidden">
        <div className="max-w-6xl w-full mx-auto flex min-h-16 sm:min-h-18 items-center gap-3 px-3 sm:px-6 pt-3 sm:pt-4 pb-2">
          <button type="button" onClick={() => setMobileMenuOpen(true)} className={`md:hidden ${GHOST_ICON}`} aria-label="Mở menu" title="Mở menu">
            <Menu className="size-4" />
          </button>
          <BrandMark />

          <nav className="hidden md:flex flex-1 min-w-0 items-center gap-0.5 lg:gap-1 overflow-x-auto [scrollbar-width:none] ml-2 lg:ml-4" aria-label="Điều hướng chính">
            {flatNav.map((item) => {
              const Icon = item.icon;
              const isActive = activeRoute === item.route;
              return (
                <button
                  key={item.route}
                  type="button"
                  onClick={() => handleSelectRoute(item.route)}
                  aria-current={isActive ? 'page' : undefined}
                  title={item.label}
                  className={`h-8 shrink-0 inline-flex items-center gap-1.5 px-2.5 rounded-lg text-sm whitespace-nowrap cursor-pointer transition-[background-color,color,scale] duration-150 active:scale-[0.97] ${
                    isActive ? 'bg-slate-100 text-slate-950 font-medium' : 'text-slate-500 hover:bg-slate-100 hover:text-slate-950'
                  }`}
                >
                  <Icon className="hidden lg:block size-4" aria-hidden="true" />
                  {item.short || item.label}
                  <CountChip value={item.badge} />
                </button>
              );
            })}
          </nav>

          <div className="ml-auto flex items-center gap-1 shrink-0">
            <NotificationBell handleSelectRoute={handleSelectRoute} />
            <span className="hidden lg:block h-5 w-px bg-slate-200 mx-1.5" aria-hidden="true" />
            <span className="hidden lg:flex items-center gap-2" title={data?.parent?.email}>
              <Avatar name={data?.parent?.name} />
              <span className="hidden lg:block text-sm text-slate-700 max-w-40 truncate">{data?.parent?.name}</span>
            </span>
            <button type="button" onClick={handleLogout} className={`hidden md:inline-flex ${GHOST_ICON}`} aria-label="Đăng xuất" title="Đăng xuất">
              <LogOut className="size-4" />
            </button>
          </div>
        </div>
        <div className="max-w-6xl mx-auto px-4 sm:px-6 pb-2 text-xs text-slate-500 flex">
          <DeviceSentence data={data} />
        </div>
      </header>

      <main id="noi-dung" className="reveal px-4 sm:px-6 pt-4 pb-24 md:pb-10 max-w-6xl w-full mx-auto space-y-8 flex-1">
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
                isActive ? 'text-slate-950' : 'text-slate-500'
              }`}
            >
              <Icon className="size-5" />
              <span className={`text-2xs ${isActive ? 'font-semibold' : 'font-medium'}`}>{tab.label}</span>
              <CountChip value={tab.badge} className="absolute top-0 right-3" />
            </button>
          );
        })}
        <button
          type="button"
          onClick={() => setMobileMenuOpen(true)}
          className="flex-1 py-1.5 flex flex-col items-center gap-1 text-slate-500 cursor-pointer"
        >
          <Menu className="size-5" />
          <span className="text-2xs font-medium">Thêm</span>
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
