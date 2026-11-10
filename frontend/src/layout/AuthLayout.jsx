// File: src/layout/AuthLayout.jsx
// Khung màn đăng nhập theo vertigo/DESIGN.md: thanh trên chỉ có tên ứng dụng, một cột hẹp ở giữa trang, không gì khác.
import { ShieldCheck } from 'lucide-react';

export default function AuthLayout({ children }) {
  return (
    <div className="min-h-dvh flex flex-col bg-paper text-ink font-sans text-sm antialiased [&_*:focus-visible]:outline-none">
      <header className="flex min-h-16 sm:min-h-18 items-center gap-2 px-4 sm:px-6 pt-3 sm:pt-4 pb-2">
        <ShieldCheck className="size-4" aria-hidden="true" />
        <span className="text-sm font-semibold">OpenGuard Kids</span>
      </header>
      <main className="flex flex-1 items-center justify-center px-4 pb-16">
        <div className="w-full max-w-xs">{children}</div>
      </main>
    </div>
  );
}
