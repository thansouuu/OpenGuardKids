import React, { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useApp } from "../context/AppContext";

export default function ChildViewPage() {
  const { selectedChild, selectedChildId, user } = useApp();
  const [searchParams] = useSearchParams();

  const standaloneSaved = (() => {
    try {
      return JSON.parse(localStorage.getItem("ogk_standalone_child") || "null");
    } catch {
      return null;
    }
  })();

  const effectiveChildId =
    Number(searchParams.get("child_id")) || selectedChildId || standaloneSaved?.id || 1;
  const effectiveToken =
    searchParams.get("token") ||
    selectedChild?.child_view_token ||
    standaloneSaved?.child_view_token ||
    "";

  const [summary, setSummary] = useState(null);
  const [auditLogs, setAuditLogs] = useState([]);

  const loadChildView = async () => {
    if (!effectiveChildId || !effectiveToken) return;
    const headers = { "X-Child-View-Token": effectiveToken };
    const [sumRes, auditRes] = await Promise.all([
      fetch(`/api/v1/reports/${effectiveChildId}/summary?period=day`, { headers }),
      fetch(`/api/v1/audit/${effectiveChildId}?page=1&limit=20`, { headers }),
    ]);
    if (sumRes.ok) setSummary(await sumRes.json());
    if (auditRes.ok) {
      const aData = await auditRes.json();
      setAuditLogs(aData.items || []);
    }
  };

  useEffect(() => {
    loadChildView();
  }, [effectiveChildId, effectiveToken]);

  return (
    <div className="space-y-5">
      <div className="bg-emerald-600 text-white rounded-2xl p-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-bold">
            🌱 Hôm nay {summary?.child_name || selectedChild?.child_name || "em"} đã dùng gì?
          </h1>
          <p className="text-xs text-emerald-100 mt-0.5">
            Mã xem của con (dùng để đăng nhập): <strong>{effectiveToken || "-"}</strong>
          </p>
        </div>
        {!user && (
          <Link
            to="/login"
            className="bg-white text-emerald-900 font-bold text-xs px-3.5 py-2 rounded-xl"
          >
            ← Quay lại đăng nhập
          </Link>
        )}
      </div>

      {/* Tóm tắt của con */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div className="bg-white rounded-2xl p-4 border border-slate-200">
          <div className="text-xs text-slate-500">Thời gian dùng máy hôm nay</div>
          <div className="text-2xl font-extrabold text-slate-900 mt-1">
            {summary?.total_duration_minutes || 0} phút
          </div>
        </div>
        <div className="bg-white rounded-2xl p-4 border border-slate-200">
          <div className="text-xs text-slate-500">Số yêu cầu em đã gửi cho bố mẹ</div>
          <div className="text-2xl font-extrabold text-slate-900 mt-1">
            {summary?.unlock_requests?.length || 0} yêu cầu
          </div>
        </div>
      </div>

      {/* Lịch sử thay đổi của bố mẹ */}
      <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-5 space-y-3">
        <h2 className="text-xs font-bold uppercase text-slate-500">
          Lịch sử thay đổi cài đặt của Bố Mẹ
        </h2>

        {auditLogs.length === 0 ? (
          <div className="text-xs text-slate-400 bg-slate-50 p-4 rounded-xl text-center">
            Chưa có thay đổi nào.
          </div>
        ) : (
          <div className="space-y-2">
            {auditLogs.map((log) => (
              <div
                key={log.id}
                className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 text-xs flex flex-wrap items-center justify-between gap-2"
              >
                <div>
                  <span className="font-bold text-slate-900">{log.actor_name}</span>
                  <span className="text-slate-600 ml-2">đã thực hiện: {log.action}</span>
                </div>
                <span className="text-slate-400">{log.timestamp}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
