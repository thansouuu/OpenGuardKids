import React, { useEffect, useState } from "react";
import { useApp } from "../context/AppContext";

const DAY_LABELS = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"];

export default function PoliciesPage() {
  const { selectedChildId, selectedChild, getAuthHeaders, showToast } = useApp();

  const [weekdayLimit, setWeekdayLimit] = useState(60);
  const [weekendLimit, setWeekendLimit] = useState(120);
  const [curfewStart, setCurfewStart] = useState("22:00");
  const [curfewEnd, setCurfewEnd] = useState("06:00");
  const [safesearchEnabled, setSafesearchEnabled] = useState(true);
  const [categories, setCategories] = useState({
    education: false,
    entertainment: false,
    social: true,
    games: true,
    inappropriate: true,
    doh: true,
  });
  const [schedule7x48, setSchedule7x48] = useState(() =>
    Array.from({ length: 7 }, () => Array.from({ length: 48 }, (_, s) => s >= 12 && s < 44))
  );

  const loadPolicy = async () => {
    if (!selectedChildId) return;
    const res = await fetch(`/api/v1/policy/${selectedChildId}`, {
      headers: getAuthHeaders(),
    });
    if (res.ok) {
      const data = await res.json();
      setWeekdayLimit(data.weekday_limit_minutes);
      setWeekendLimit(data.weekend_limit_minutes);
      setCurfewStart(data.curfew_start);
      setCurfewEnd(data.curfew_end);
      setSafesearchEnabled(data.safesearch_enabled);
      setCategories(data.active_categories || {});
      if (data.weekly_schedule) {
        setSchedule7x48(data.weekly_schedule);
      }
    }
  };

  useEffect(() => {
    loadPolicy();
  }, [selectedChildId]);

  const toggleSlot = (dayIdx, slotIdx) => {
    setSchedule7x48((prev) =>
      prev.map((row, d) =>
        d === dayIdx ? row.map((val, s) => (s === slotIdx ? !val : val)) : row
      )
    );
  };

  const handleApplyPreset = async (agePreset) => {
    if (!selectedChildId) return;
    const res = await fetch(`/api/v1/policy/${selectedChildId}`, {
      method: "PUT",
      headers: getAuthHeaders(),
      body: JSON.stringify({ apply_age_preset: agePreset }),
    });
    if (res.ok) {
      await loadPolicy();
      showToast(`Đã áp dụng mức mặc định cho nhóm ${agePreset} tuổi.`, "success");
    }
  };

  const handleSavePolicy = async () => {
    if (!selectedChildId) return;
    const res = await fetch(`/api/v1/policy/${selectedChildId}`, {
      method: "PUT",
      headers: getAuthHeaders(),
      body: JSON.stringify({
        weekday_limit_minutes: Number(weekdayLimit),
        weekend_limit_minutes: Number(weekendLimit),
        curfew_start: curfewStart,
        curfew_end: curfewEnd,
        safesearch_enabled: safesearchEnabled,
        web_categories: categories,
        weekly_schedule: schedule7x48,
      }),
    });
    if (!res.ok) {
      showToast("Không thể lưu thay đổi.", "error");
      return;
    }
    showToast("Đã lưu cài đặt!", "success");
  };

  return (
    <div className="space-y-5">
      {/* Tiêu đề & Nút chọn nhanh theo tuổi */}
      <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-bold text-slate-900">
            Giới hạn & Lịch dùng máy của {selectedChild?.child_name || "con"}
          </h1>
          <p className="text-xs text-slate-500">Chọn nhanh theo độ tuổi hoặc tự điều chỉnh bên dưới</p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => handleApplyPreset("6-11")}
            className="bg-indigo-50 hover:bg-indigo-100 text-indigo-700 font-bold text-xs px-3 py-2 rounded-xl"
          >
            Mặc định 6–11 tuổi
          </button>
          <button
            onClick={() => handleApplyPreset("12-15")}
            className="bg-purple-50 hover:bg-purple-100 text-purple-700 font-bold text-xs px-3 py-2 rounded-xl"
          >
            Mặc định 12–15 tuổi
          </button>
        </div>
      </div>

      {/* Thời gian dùng mỗi ngày */}
      <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-5 space-y-3">
        <h2 className="text-xs font-bold uppercase text-slate-500">Thời gian cho phép mỗi ngày</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3">
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">
              Ngày thường (phút)
            </label>
            <input
              type="number"
              value={weekdayLimit}
              onChange={(e) => setWeekdayLimit(e.target.value)}
              className="w-full text-sm font-bold px-3 py-2 rounded-xl border border-slate-300"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">
              Cuối tuần (phút)
            </label>
            <input
              type="number"
              value={weekendLimit}
              onChange={(e) => setWeekendLimit(e.target.value)}
              className="w-full text-sm font-bold px-3 py-2 rounded-xl border border-slate-300"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">
              Giờ đi ngủ (từ)
            </label>
            <input
              type="text"
              value={curfewStart}
              onChange={(e) => setCurfewStart(e.target.value)}
              placeholder="22:00"
              className="w-full text-sm px-3 py-2 rounded-xl border border-slate-300"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">
              Đến sáng
            </label>
            <input
              type="text"
              value={curfewEnd}
              onChange={(e) => setCurfewEnd(e.target.value)}
              placeholder="06:00"
              className="w-full text-sm px-3 py-2 rounded-xl border border-slate-300"
            />
          </div>
        </div>
      </div>

      {/* Chặn trang web */}
      <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-xs font-bold uppercase text-slate-500">Chặn nội dung web</h2>
          <label className="flex items-center gap-2 text-xs font-semibold text-indigo-700 cursor-pointer">
            <input
              type="checkbox"
              checked={safesearchEnabled}
              onChange={(e) => setSafesearchEnabled(e.target.checked)}
              className="w-4 h-4"
            />
            Bật tìm kiếm an toàn (Google / YouTube)
          </label>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2.5 text-xs">
          {[
            { key: "social", label: "Mạng xã hội" },
            { key: "games", label: "Trò chơi trực tuyến" },
            { key: "inappropriate", label: "Nội dung không phù hợp" },
            { key: "entertainment", label: "Giải trí" },
            { key: "education", label: "Học tập" },
            { key: "doh", label: "Chống vượt rào bộ lọc" },
          ].map((item) => (
            <label
              key={item.key}
              className="flex items-center gap-2.5 bg-slate-50 p-3 rounded-xl border border-slate-200 cursor-pointer"
            >
              <input
                type="checkbox"
                checked={!!categories[item.key]}
                onChange={(e) =>
                  setCategories((prev) => ({ ...prev, [item.key]: e.target.checked }))
                }
                className="w-4 h-4"
              />
              <span className="font-medium text-slate-800">Chặn {item.label}</span>
            </label>
          ))}
        </div>
      </div>

      {/* Lịch tuần */}
      <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-xs font-bold uppercase text-slate-500">Lịch dùng máy trong tuần</h2>
          <span className="text-xs text-slate-500">
            Bấm vào ô để đổi: 🟩 Cho phép / 🟥 Khóa
          </span>
        </div>

        <div className="overflow-x-auto bg-slate-50 p-3 rounded-xl border border-slate-200">
          <div className="space-y-1 min-w-[740px]">
            {schedule7x48.map((row, dIdx) => (
              <div key={dIdx} className="flex items-center gap-1.5">
                <span className="w-8 text-xs font-bold text-slate-600">{DAY_LABELS[dIdx]}</span>
                <div className="flex gap-[2px]">
                  {row.map((allowed, sIdx) => {
                    const hh = String(Math.floor(sIdx / 2)).padStart(2, "0");
                    const mm = sIdx % 2 === 0 ? "00" : "30";
                    return (
                      <div
                        key={sIdx}
                        onClick={() => toggleSlot(dIdx, sIdx)}
                        title={`${DAY_LABELS[dIdx]} ${hh}:${mm}`}
                        className={`w-3.5 h-4 rounded-sm cursor-pointer ${
                          allowed ? "bg-emerald-500" : "bg-rose-400"
                        }`}
                      />
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        </div>

        <button
          onClick={handleSavePolicy}
          className="w-full bg-indigo-600 hover:bg-indigo-700 text-white font-bold text-sm py-3 rounded-xl transition"
        >
          Lưu cài đặt
        </button>
      </div>
    </div>
  );
}
