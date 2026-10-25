import React from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { useApp } from "../context/AppContext";

export default function Navbar() {
  const {
    user,
    childrenList,
    selectedChildId,
    setSelectedChildId,
    logoutParent,
  } = useApp();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logoutParent();
    navigate("/login");
  };

  const navLinkClass = ({ isActive }) =>
    `px-3.5 py-2 rounded-lg text-xs font-semibold transition ${
      isActive
        ? "bg-indigo-600 text-white"
        : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
    }`;

  return (
    <header className="bg-white border-b border-slate-200 sticky top-0 z-30">
      <div className="max-w-7xl mx-auto px-4 py-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <span className="text-xl">🛡️</span>
          <span className="font-bold text-base text-slate-900">OpenGuard Kids</span>
        </div>

        {user && (
          <nav className="flex flex-wrap items-center gap-1">
            <NavLink to="/dashboard" className={navLinkClass}>
              Tổng quan
            </NavLink>
            <NavLink to="/policies" className={navLinkClass}>
              Giới hạn & Lịch dùng
            </NavLink>
            <NavLink to="/reports" className={navLinkClass}>
              Hoạt động
            </NavLink>
            <NavLink to="/enroll" className={navLinkClass}>
              Kết nối máy
            </NavLink>
            <NavLink to="/child-view" className={navLinkClass}>
              Góc của con
            </NavLink>
          </nav>
        )}

        {user && (
          <div className="flex items-center gap-2">
            {childrenList.length > 0 && (
              <select
                value={selectedChildId || ""}
                onChange={(e) => setSelectedChildId(Number(e.target.value))}
                className="text-xs font-semibold bg-slate-100 px-3 py-2 rounded-lg border border-slate-200 text-slate-800"
              >
                {childrenList.map((child) => (
                  <option key={child.id} value={child.id}>
                    👶 {child.child_name} ({child.age_group} tuổi)
                  </option>
                ))}
              </select>
            )}

            <span className="text-xs text-slate-500 hidden sm:inline">
              {user.full_name}
            </span>

            <button
              onClick={handleLogout}
              className="text-xs text-rose-600 hover:bg-rose-50 font-semibold px-3 py-2 rounded-lg transition"
            >
              Đăng xuất
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
