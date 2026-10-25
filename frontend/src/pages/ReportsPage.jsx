import React, { useEffect, useState } from "react";
import { useApp } from "../context/AppContext";

export default function ReportsPage() {
  const { selectedChildId, selectedChild, getAuthHeaders, showToast } = useApp();

  const [period, setPeriod] = useState("day");
  const [report, setReport] = useState(null);

  const loadReport = async (targetPeriod = period) => {
    if (!selectedChildId) return;
    const res = await fetch(`/api/v1/reports/${selectedChildId}/summary?period=${targetPeriod}`, {
      headers: getAuthHeaders(),
    });
    if (res.ok) {
      setReport(await res.json());
    }
  };

  useEffect(() => {
    loadReport(period);
  }, [selectedChildId, period]);

  const handleWipeChildData = async () => {
    if (!selectedChildId) return;
    if (!window.confirm("Xóa toàn bộ lịch sử hoạt động của con?")) return;

    const res = await fetch(`/api/v1/children/${selectedChildId}/data`, {
      method: "DELETE",
      headers: getAuthHeaders(),
    });
    if (res.ok) {
      showToast("Đã xóa toàn bộ lịch sử hoạt động của con.", "success");
      loadReport(period);
    }
  };

  return (
    <div className="space-y-5">
      {/* Chọn ngày / tuần */}
      <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-bold text-slate-900">
            Hoạt động của {selectedChild?.child_name || "con"}
          </h1>
          <p className="text-xs text-slate-500">Tổng hợp ứng dụng và trang web đã dùng</p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => setPeriod("day")}
            className={`text-xs font-bold px-3.5 py-2 rounded-xl ${
              period === "day" ? "bg-indigo-600 text-white" : "bg-slate-100 text-slate-700"
            }`}
          >
            Hôm nay
          </button>
          <button
            onClick={() => setPeriod("week")}
            className={`text-xs font-bold px-3.5 py-2 rounded-xl ${
              period === "week" ? "bg-indigo-600 text-white" : "bg-slate-100 text-slate-700"
            }`}
          >
            7 ngày qua
          </button>
        </div>
      </div>

      {/* Số liệu tóm tắt */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm">
          <div className="text-xs text-slate-500">Tổng thời gian dùng ứng dụng</div>
          <div className="text-2xl font-extrabold text-slate-900 mt-1">
            {report?.total_duration_minutes || 0} phút
          </div>
        </div>

        <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm">
          <div className="text-xs text-slate-500">Số lần vào trang/ứng dụng bị hạn chế</div>
          <div className="text-2xl font-extrabold text-rose-600 mt-1">
            {report?.blocked_summary?.total_blocked || 0} lần
          </div>
        </div>
      </div>

      {/* Ứng dụng & Trang web nhiều nhất */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-5 space-y-3">
          <h2 className="text-xs font-bold uppercase text-slate-500">Ứng dụng dùng nhiều nhất</h2>
          {!report?.top_10_apps || report.top_10_apps.length === 0 ? (
            <div className="text-xs text-slate-400">Chưa có dữ liệu.</div>
          ) : (
            <div className="space-y-2">
              {report.top_10_apps.map((app, i) => (
                <div
                  key={i}
                  className="flex items-center justify-between bg-slate-50 px-3.5 py-2 rounded-xl text-xs"
                >
                  <span className="font-semibold text-slate-800">{app.subject}</span>
                  <span className="text-indigo-600 font-bold">{app.duration_minutes} phút</span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-5 space-y-3">
          <h2 className="text-xs font-bold uppercase text-slate-500">Trang web truy cập nhiều nhất</h2>
          {!report?.top_10_domains || report.top_10_domains.length === 0 ? (
            <div className="text-xs text-slate-400">Chưa có dữ liệu.</div>
          ) : (
            <div className="space-y-2">
              {report.top_10_domains.map((dom, i) => (
                <div
                  key={i}
                  className="flex items-center justify-between bg-slate-50 px-3.5 py-2 rounded-xl text-xs"
                >
                  <span className="font-semibold text-slate-800">{dom.subject}</span>
                  <span className="text-emerald-700 font-bold">{dom.queries} lần</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Nút xóa dữ liệu */}
      <div className="bg-white border border-rose-200 rounded-2xl p-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-bold text-rose-900">Xóa dữ liệu hoạt động</h3>
          <p className="text-xs text-slate-500">
            Dữ liệu tự động xóa sau 90 ngày, hoặc bạn có thể xóa ngay bất cứ lúc nào.
          </p>
        </div>
        <button
          onClick={handleWipeChildData}
          className="bg-rose-600 hover:bg-rose-700 text-white font-bold text-xs px-4 py-2.5 rounded-xl"
        >
          🗑️ Xóa toàn bộ dữ liệu của con
        </button>
      </div>
    </div>
  );
}
