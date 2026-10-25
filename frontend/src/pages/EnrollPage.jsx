import React, { useState } from "react";
import { useApp } from "../context/AppContext";

export default function EnrollPage() {
  const {
    selectedChildId,
    selectedChild,
    getAuthHeaders,
    showToast,
  } = useApp();

  const [consentConfirmed, setConsentConfirmed] = useState(true);
  const [codeInfo, setCodeInfo] = useState(null);

  const handleGenerateCode = async () => {
    if (!selectedChildId) return;
    if (!consentConfirmed) {
      showToast("Vui lòng tích đồng ý trước khi tạo mã.", "error");
      return;
    }
    const res = await fetch("/api/v1/enroll/generate-code", {
      method: "POST",
      headers: getAuthHeaders(),
      body: JSON.stringify({
        child_id: selectedChildId,
        consent_confirmed: consentConfirmed,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      showToast("Không thể tạo mã kết nối.", "error");
      return;
    }
    setCodeInfo(data);
    showToast(`Đã tạo mã: ${data.code}`, "success");
  };

  return (
    <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-6 space-y-5">
      <div>
        <h1 className="text-base font-bold text-slate-900">
          Kết nối máy tính của {selectedChild?.child_name || "con"}
        </h1>
        <p className="text-xs text-slate-500 mt-0.5">
          Tạo mã gồm 8 ký tự rồi nhập vào máy tính của con để kết nối
        </p>
      </div>

      <label className="flex items-start gap-2.5 cursor-pointer bg-slate-50 p-3.5 rounded-xl border border-slate-200">
        <input
          type="checkbox"
          checked={consentConfirmed}
          onChange={(e) => setConsentConfirmed(e.target.checked)}
          className="mt-0.5 w-4 h-4 rounded"
        />
        <span className="text-xs text-slate-700">
          Tôi là phụ huynh/người giám hộ của bé và đồng ý kết nối thiết bị này.
        </span>
      </label>

      <button
        onClick={handleGenerateCode}
        className="bg-indigo-600 hover:bg-indigo-700 text-white font-bold text-xs px-5 py-3 rounded-xl"
      >
        Tạo mã 8 ký tự
      </button>

      {codeInfo && (
        <div className="bg-slate-900 text-white rounded-2xl p-6 text-center space-y-2">
          <div className="text-xs text-slate-400">Nhập mã này vào máy tính của con (có hiệu lực 10 phút):</div>
          <div className="text-3xl font-mono font-extrabold tracking-widest text-amber-400">
            {codeInfo.code}
          </div>
        </div>
      )}
    </div>
  );
}
