import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useApp } from "../context/AppContext";

export default function DashboardPage() {
  const {
    selectedChild,
    selectedChildId,
    setSelectedChildId,
    getAuthHeaders,
    showToast,
    fetchParentProfile,
  } = useApp();

  const [requests, setRequests] = useState([]);
  const [newChildName, setNewChildName] = useState("");
  const [newChildAge, setNewChildAge] = useState("6-11");

  const loadDashboardData = async () => {
    if (!selectedChildId) return;
    const res = await fetch(`/api/v1/reports/${selectedChildId}/summary?period=day`, {
      headers: getAuthHeaders(),
    });
    if (res.ok) {
      const data = await res.json();
      setRequests(data.unlock_requests || []);
    }
  };

  useEffect(() => {
    loadDashboardData();
  }, [selectedChildId]);

  const handleUrgentCommand = async (type, payload, label, targetDeviceId = null) => {
    if (!selectedChildId) return;
    const body = { type, payload };
    if (targetDeviceId) body.device_id = targetDeviceId;

    const res = await fetch(`/api/v1/commands/${selectedChildId}/urgent`, {
      method: "POST",
      headers: getAuthHeaders(),
      body: JSON.stringify(body),
    });
    const data = await res.json();
    if (!res.ok) {
      showToast(data.detail || "Chưa có máy tính nào kết nối.", "error");
      return;
    }
    showToast(`Đã gửi lệnh: ${label}`, "success");
  };

  const handleReviewRequest = async (reqId, statusDecision) => {
    const note =
      statusDecision === "APPROVED"
        ? "Bố/Mẹ đồng ý cho con thêm 15 phút nhé!"
        : "Đã muộn rồi, mai con dùng tiếp nhé!";
    const res = await fetch(`/api/v1/requests/${reqId}/review`, {
      method: "POST",
      headers: getAuthHeaders(),
      body: JSON.stringify({
        status: statusDecision,
        parent_response_note: note,
        extra_minutes: 15,
      }),
    });
    if (res.ok) {
      showToast(
        statusDecision === "APPROVED" ? "Đã đồng ý yêu cầu của con." : "Đã từ chối yêu cầu.",
        "success"
      );
      loadDashboardData();
    }
  };

  const handleCreateChild = async (e) => {
    e.preventDefault();
    if (!newChildName.trim()) return;
    const res = await fetch("/api/v1/auth/children", {
      method: "POST",
      headers: getAuthHeaders(),
      body: JSON.stringify({
        child_name: newChildName.trim(),
        birth_year: 2015,
        age_group: newChildAge,
      }),
    });
    if (res.ok) {
      const created = await res.json();
      setNewChildName("");
      await fetchParentProfile();
      setSelectedChildId(created.id);
      showToast(`Đã thêm hồ sơ: ${created.child_name}`, "success");
    }
  };

  return (
    <div className="space-y-5">
      {/* Thêm hồ sơ con */}
      <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-bold text-slate-900">
            Hồ sơ của {selectedChild?.child_name || "con"}
          </h1>
          <p className="text-xs text-slate-500">Điều khiển các máy tính đã kết nối của con</p>
        </div>

        <form onSubmit={handleCreateChild} className="flex items-center gap-2">
          <input
            type="text"
            value={newChildName}
            onChange={(e) => setNewChildName(e.target.value)}
            placeholder="Tên bé mới"
            className="text-xs px-3 py-2 rounded-xl border border-slate-300"
          />
          <select
            value={newChildAge}
            onChange={(e) => setNewChildAge(e.target.value)}
            className="text-xs px-2.5 py-2 rounded-xl border border-slate-300 bg-white"
          >
            <option value="6-11">6–11 tuổi</option>
            <option value="12-15">12–15 tuổi</option>
          </select>
          <button
            type="submit"
            className="bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-bold px-3.5 py-2 rounded-xl"
          >
            + Thêm con
          </button>
        </form>
      </div>

      {/* Điều khiển tất cả máy của con cùng lúc */}
      <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-5 space-y-3">
        <h2 className="text-xs font-bold uppercase text-slate-500">
          Điều khiển tất cả máy của {selectedChild?.child_name}
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <button
            onClick={() =>
              handleUrgentCommand("LOCK_NOW", { reason: "Bố mẹ khóa toàn bộ máy" }, "Khóa tất cả máy")
            }
            className="bg-rose-600 hover:bg-rose-500 text-white font-bold text-xs py-3 rounded-xl"
          >
            🔒 Khóa tất cả máy
          </button>
          <button
            onClick={() =>
              handleUrgentCommand("UNLOCK", { reason: "Bố mẹ mở khóa tất cả máy" }, "Mở khóa tất cả máy")
            }
            className="bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-xs py-3 rounded-xl"
          >
            🔓 Mở khóa tất cả máy
          </button>
          <button
            onClick={() =>
              handleUrgentCommand("ADD_TIME", { minutes: 15, reason: "Cộng 15 phút" }, "Cộng 15 phút")
            }
            className="bg-amber-400 hover:bg-amber-300 text-slate-950 font-bold text-xs py-3 rounded-xl"
          >
            ⏱️ Cộng thêm 15 phút
          </button>
        </div>
      </div>

      {/* Danh sách từng máy tính đã kết nối & nút điều khiển riêng từng máy */}
      <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-5 space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-xs font-bold uppercase text-slate-500">
            Danh sách máy tính đang kết nối ({selectedChild?.devices?.length || 0} máy)
          </h2>
          <Link to="/enroll" className="text-xs font-bold text-indigo-600 hover:underline">
            + Lấy mã kết nối máy mới
          </Link>
        </div>

        {!selectedChild?.devices || selectedChild.devices.length === 0 ? (
          <div className="text-xs text-slate-500 bg-slate-50 p-4 rounded-xl text-center">
            Chưa có máy tính nào kết nối. Hãy sang mục <strong>Kết nối máy</strong> để lấy mã 8 ký tự cho Máy #1 và Máy #2.
          </div>
        ) : (
          <div className="space-y-2.5">
            {selectedChild.devices.map((dev) => (
              <div
                key={dev.device_id}
                className="p-4 rounded-xl border border-slate-200 flex flex-wrap items-center justify-between gap-3"
              >
                <div>
                  <div className="text-xs font-bold text-slate-900">
                    {dev.is_online ? "🟢 Đang bật" : "⚪ Đang tắt"} — {dev.device_name}
                  </div>
                  <div className="text-xs text-slate-500 mt-1">
                    Đã giải trí: {Math.round(dev.entertainment_used_sec / 60)} phút · Học tập:{" "}
                    {Math.round(dev.study_used_sec / 60)} phút
                  </div>
                </div>

                {/* Nút điều khiển riêng cho từng máy */}
                <div className="flex items-center gap-2">
                  <button
                    onClick={() =>
                      handleUrgentCommand(
                        "LOCK_NOW",
                        { reason: `Khóa riêng máy ${dev.device_name}` },
                        `Khóa ${dev.device_name}`,
                        dev.device_id
                      )
                    }
                    className="bg-rose-50 hover:bg-rose-100 text-rose-700 font-bold text-xs px-3 py-1.5 rounded-lg border border-rose-200"
                  >
                    🔒 Khóa máy này
                  </button>
                  <button
                    onClick={() =>
                      handleUrgentCommand(
                        "UNLOCK",
                        { reason: `Mở khóa máy ${dev.device_name}` },
                        `Mở ${dev.device_name}`,
                        dev.device_id
                      )
                    }
                    className="bg-emerald-50 hover:bg-emerald-100 text-emerald-700 font-bold text-xs px-3 py-1.5 rounded-lg border border-emerald-200"
                  >
                    🔓 Mở máy này
                  </button>
                  <button
                    onClick={() =>
                      handleUrgentCommand(
                        "ADD_TIME",
                        { minutes: 15, reason: `Cộng 15p cho ${dev.device_name}` },
                        `+15p cho ${dev.device_name}`,
                        dev.device_id
                      )
                    }
                    className="bg-amber-50 hover:bg-amber-100 text-amber-800 font-bold text-xs px-3 py-1.5 rounded-lg border border-amber-200"
                  >
                    +15 phút
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Lời nhắn xin thêm giờ của con */}
      <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-5 space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-xs font-bold uppercase text-slate-500">Yêu cầu từ con</h2>
          <button
            onClick={loadDashboardData}
            className="text-xs text-indigo-600 font-semibold hover:underline"
          >
            Làm mới
          </button>
        </div>

        {requests.length === 0 ? (
          <div className="text-xs text-slate-400 bg-slate-50 p-4 rounded-xl text-center">
            Chưa có yêu cầu nào từ con.
          </div>
        ) : (
          <div className="space-y-2.5">
            {requests.map((req) => (
              <div
                key={req.id}
                className="p-3.5 rounded-xl border border-slate-200 flex flex-wrap items-center justify-between gap-3"
              >
                <div>
                  <div className="text-xs font-bold text-slate-900">
                    {req.request_type === "TIME_EXTENSION"
                      ? `Xin thêm ${req.subject} phút`
                      : `Xin mở trang ${req.subject}`}
                  </div>
                  <div className="text-xs text-slate-600 mt-0.5">"{req.reason}"</div>
                </div>

                {req.status === "PENDING" ? (
                  <div className="flex gap-2">
                    <button
                      onClick={() => handleReviewRequest(req.id, "APPROVED")}
                      className="bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs px-3 py-1.5 rounded-lg"
                    >
                      Đồng ý
                    </button>
                    <button
                      onClick={() => handleReviewRequest(req.id, "REJECTED")}
                      className="bg-rose-600 hover:bg-rose-700 text-white font-bold text-xs px-3 py-1.5 rounded-lg"
                    >
                      Từ chối
                    </button>
                  </div>
                ) : (
                  <span
                    className={`text-xs font-bold ${
                      req.status === "APPROVED" ? "text-emerald-600" : "text-rose-600"
                    }`}
                  >
                    {req.status === "APPROVED" ? "Đã đồng ý" : "Đã từ chối"}
                  </span>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
