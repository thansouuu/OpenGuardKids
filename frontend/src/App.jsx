import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppProvider, useApp } from "./context/AppContext";
import Navbar from "./components/Navbar";
import AgentSimulatorWidget from "./components/AgentSimulatorWidget";
import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";
import DashboardPage from "./pages/DashboardPage";
import PoliciesPage from "./pages/PoliciesPage";
import ReportsPage from "./pages/ReportsPage";
import EnrollPage from "./pages/EnrollPage";
import ChildViewPage from "./pages/ChildViewPage";

function ProtectedRoute({ children }) {
  const { accessToken } = useApp();
  if (!accessToken) {
    return <Navigate to="/login" replace />;
  }
  return children;
}

function ToastBanner() {
  const { toast, setToast } = useApp();
  if (!toast) return null;

  const styleMap = {
    success: "bg-emerald-50 text-emerald-950 border-emerald-300",
    error: "bg-rose-50 text-rose-950 border-rose-300",
    info: "bg-indigo-50 text-indigo-950 border-indigo-300",
  };

  return (
    <div
      className={`max-w-7xl mx-auto mt-3 px-4 py-3 rounded-xl border shadow-sm flex items-center justify-between text-xs font-semibold ${
        styleMap[toast.type] || styleMap.info
      }`}
    >
      <span>{toast.message}</span>
      <button onClick={() => setToast(null)} className="ml-4 text-slate-500 hover:text-slate-900">
        ✕
      </button>
    </div>
  );
}

function MainLayout() {
  const { accessToken } = useApp();

  return (
    <div className="min-h-screen flex flex-col bg-slate-100">
      <Navbar />
      <div className="px-4">
        <ToastBanner />
      </div>

      <main className="max-w-7xl w-full mx-auto px-4 py-5 flex-1">
        {accessToken ? (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
            {/* Cột trái: Các trang riêng biệt sau khi đăng nhập (8 cột) */}
            <div className="lg:col-span-8">
              <Routes>
                <Route path="/login" element={<Navigate to="/dashboard" replace />} />
                <Route path="/register" element={<Navigate to="/dashboard" replace />} />
                <Route
                  path="/dashboard"
                  element={
                    <ProtectedRoute>
                      <DashboardPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/policies"
                  element={
                    <ProtectedRoute>
                      <PoliciesPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/reports"
                  element={
                    <ProtectedRoute>
                      <ReportsPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/enroll"
                  element={
                    <ProtectedRoute>
                      <EnrollPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/child-view"
                  element={
                    <ProtectedRoute>
                      <ChildViewPage />
                    </ProtectedRoute>
                  }
                />
                <Route path="*" element={<Navigate to="/dashboard" replace />} />
              </Routes>
            </div>

            {/* Cột phải cố định: Bộ mô phỏng Máy Tính Của Trẻ (OGK-Agent Simulator) (4 cột) */}
            <div className="lg:col-span-4 sticky top-28">
              <AgentSimulatorWidget />
            </div>
          </div>
        ) : (
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route path="/child-view" element={<ChildViewPage />} />
            <Route path="*" element={<Navigate to="/login" replace />} />
          </Routes>
        )}
      </main>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppProvider>
        <MainLayout />
      </AppProvider>
    </BrowserRouter>
  );
}
