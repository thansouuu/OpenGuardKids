import React, { useEffect, useRef, useState } from "react";
import { useApp } from "../context/AppContext";

function SingleChildMachineCard({ slotNumber, defaultName }) {
  const { showToast, fetchParentProfile } = useApp();
  const storageKey = `ogk_sim_machine_${slotNumber}`;

  const [device, setDevice] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem(storageKey) || "null");
    } catch {
      return null;
    }
  });
  const [wsConnected, setWsConnected] = useState(false);
  const [screenState, setScreenState] = useState({
    locked: false,
    statusText: "Máy đang mở",
    note: "Chưa có lệnh từ bố mẹ",
  });

  const [pairCode, setPairCode] = useState("");
  const [deviceName, setDeviceName] = useState(defaultName);
  const [reqType, setReqType] = useState("TIME_EXTENSION");
  const [reqSubject, setReqSubject] = useState("15");
  const [reqReason, setReqReason] = useState("Cho con xin thêm 15 phút làm bài tập ạ");

  const wsRef = useRef(null);

  const connectWs = (deviceId) => {
    if (!deviceId) return;
    if (wsRef.current) {
      try {
        wsRef.current.close();
      } catch {
        // ignore
      }
    }
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${proto}//${window.location.host}/ws/device/${deviceId}`);
    wsRef.current = ws;

    ws.onopen = () => setWsConnected(true);
    ws.onclose = () => setWsConnected(false);
    ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data);
        if (msg.type === "LOCK_NOW") {
          setScreenState({
            locked: true,
            statusText: "🔒 Máy đang bị khóa",
            note: msg.payload?.reason || "Bố mẹ đã khóa máy",
          });
        } else if (msg.type === "UNLOCK") {
          setScreenState({
            locked: false,
            statusText: "🟢 Máy đang mở",
            note: msg.payload?.reason || "Bố mẹ đã mở khóa",
          });
        } else if (msg.type === "ADD_TIME") {
          setScreenState({
            locked: false,
            statusText: `⏱️ Được cộng +${msg.payload?.minutes || 15} phút`,
            note: msg.payload?.parent_note || msg.payload?.reason || "Bố mẹ đã cộng thêm giờ",
          });
        } else if (msg.type === "SYNC_POLICY") {
          setScreenState((prev) => ({
            ...prev,
            note: "Đã cập nhật giới hạn mới từ bố mẹ",
          }));
        } else if (msg.type === "REQUEST_REJECTED") {
          setScreenState((prev) => ({
            ...prev,
            note: `Bố mẹ từ chối: ${msg.payload?.parent_note || ""}`,
          }));
        }
      } catch {
        // ignore
      }
    };
  };

  useEffect(() => {
    if (device?.deviceId) {
      connectWs(device.deviceId);
    }
    return () => {
      if (wsRef.current) {
        try {
          wsRef.current.close();
        } catch {
          // ignore
        }
      }
    };
  }, []);

  const handlePair = async () => {
    const cleanCode = pairCode.trim().toUpperCase();
    if (cleanCode.length !== 8) {
      showToast("Vui lòng nhập mã gồm 8 ký tự.", "error");
      return;
    }
    const res = await fetch("/api/v1/enroll/pair", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        code: cleanCode,
        device_name: deviceName.trim() || defaultName,
        device_fingerprint: `hw-slot-${slotNumber}-${Date.now()}`,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      showToast(data.detail || "Mã kết nối không hợp lệ.", "error");
      return;
    }
    const saved = {
      deviceId: data.device_id,
      childId: data.child_id,
      deviceName: deviceName.trim() || defaultName,
      policyVersion: data.policy.version,
    };
    setDevice(saved);
    localStorage.setItem(storageKey, JSON.stringify(saved));
    setPairCode("");
    connectWs(data.device_id);
    showToast(`Đã kết nối ${saved.deviceName}!`, "success");
    fetchParentProfile();
  };

  const handleDisconnectLocal = () => {
    if (wsRef.current) {
      try {
        wsRef.current.close();
      } catch {
        // ignore
      }
    }
    setDevice(null);
    setWsConnected(false);
    localStorage.removeItem(storageKey);
  };

  const handleSendSampleActivity = async () => {
    if (!device?.deviceId) return;
    const nowTs = Math.floor(Date.now() / 1000);
    const rand = Math.floor(Math.random() * 90000);
    const polId = `pol_child${device.childId}_v${device.policyVersion || 1}`;

    await fetch("/api/v1/heartbeat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        device_id: device.deviceId,
        policy_version: device.policyVersion || 1,
        entertainment_used_sec: slotNumber === 1 ? 1200 : 2400,
        study_used_sec: slotNumber === 1 ? 3600 : 1800,
      }),
    });

    await fetch("/api/v1/events/batch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify([
        {
          idempotency_key: `m${slotNumber}-app-${rand}`,
          ts: nowTs - 30,
          device_id: device.deviceId,
          child_id: device.childId,
          type: "app_stop",
          subject: slotNumber === 1 ? "code.exe" : "valorant.exe",
          duration_sec: 900,
          policy_id: polId,
        },
        {
          idempotency_key: `m${slotNumber}-web-${rand}`,
          ts: nowTs - 10,
          device_id: device.deviceId,
          child_id: device.childId,
          type: "domain_query",
          subject: slotNumber === 1 ? "hcmus.edu.vn" : "youtube.com",
          duration_sec: 0,
          policy_id: polId,
        },
      ]),
    });

    showToast(`Đã gửi hoạt động từ ${device.deviceName}`, "success");
    fetchParentProfile();
  };

  const handleSendRequest = async () => {
    if (!device?.deviceId) return;
    const res = await fetch("/api/v1/requests", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        device_id: device.deviceId,
        child_id: device.childId,
        request_type: reqType,
        subject: reqSubject,
        reason: reqReason,
      }),
    });
    if (res.ok) {
      showToast(`Đã gửi yêu cầu từ ${device.deviceName}`, "success");
    }
  };

  return (
    <div className="bg-slate-900 text-slate-100 rounded-2xl border border-slate-800 p-4 space-y-3">
      <div className="flex items-center justify-between border-b border-slate-800 pb-2.5">
        <div className="flex items-center gap-2">
          <span>{slotNumber === 1 ? "🖥️" : "💻"}</span>
          <div>
            <div className="text-xs font-bold text-amber-400">
              Máy của con #{slotNumber}: {device ? device.deviceName : defaultName}
            </div>
            <div className="text-[11px] text-slate-400">
              {device ? `Mã máy: ${device.deviceId}` : "Chưa kết nối"}
            </div>
          </div>
        </div>
        <span className="text-[11px] font-semibold">
          {wsConnected ? "🟢 Đang bật" : "⚪ Chưa kết nối"}
        </span>
      </div>

      {/* Nếu chưa ghép đôi -> hiện ô nhập mã 8 ký tự */}
      {!device ? (
        <div className="space-y-2">
          <input
            type="text"
            value={deviceName}
            onChange={(e) => setDeviceName(e.target.value)}
            placeholder="Đặt tên máy (VD: PC Phòng Học)"
            className="w-full text-xs px-3 py-2 rounded-lg bg-slate-800 border border-slate-700 text-white"
          />
          <div className="flex gap-2">
            <input
              type="text"
              value={pairCode}
              onChange={(e) => setPairCode(e.target.value)}
              placeholder="Nhập mã 8 ký tự"
              className="flex-1 text-xs font-mono uppercase px-3 py-2 rounded-lg bg-slate-800 border border-slate-700 text-amber-300"
            />
            <button
              onClick={handlePair}
              className="bg-amber-400 hover:bg-amber-300 text-slate-950 font-bold text-xs px-4 py-2 rounded-lg"
            >
              Kết nối
            </button>
          </div>
        </div>
      ) : (
        <div className="space-y-3">
          {/* Màn hình trạng thái hiện tại của máy con */}
          <div
            className={`rounded-xl p-3 text-center border ${
              screenState.locked
                ? "bg-rose-950 border-rose-500"
                : "bg-emerald-950/60 border-emerald-500/40"
            }`}
          >
            <div className="text-xs font-bold">{screenState.statusText}</div>
            <div className="text-[11px] text-slate-300 mt-0.5">{screenState.note}</div>
          </div>

          <button
            onClick={handleSendSampleActivity}
            className="w-full bg-slate-800 hover:bg-slate-700 text-slate-200 font-semibold text-xs py-2 rounded-lg border border-slate-700"
          >
            📤 Gửi hoạt động dùng máy lên máy mẹ
          </button>

          {/* Form xin thêm giờ từ máy này */}
          <div className="space-y-1.5 pt-2 border-t border-slate-800">
            <div className="grid grid-cols-2 gap-1.5">
              <select
                value={reqType}
                onChange={(e) => {
                  setReqType(e.target.value);
                  setReqSubject(e.target.value === "TIME_EXTENSION" ? "15" : "scratch.mit.edu");
                }}
                className="text-xs px-2 py-1.5 rounded-lg bg-slate-800 border border-slate-700 text-white"
              >
                <option value="TIME_EXTENSION">Xin thêm phút</option>
                <option value="UNBLOCK_DOMAIN">Xin mở web</option>
              </select>
              <input
                type="text"
                value={reqSubject}
                onChange={(e) => setReqSubject(e.target.value)}
                className="text-xs px-2.5 py-1.5 rounded-lg bg-slate-800 border border-slate-700 text-white"
              />
            </div>
            <div className="flex gap-1.5">
              <input
                type="text"
                value={reqReason}
                onChange={(e) => setReqReason(e.target.value)}
                placeholder="Lời nhắn gửi mẹ..."
                className="flex-1 text-xs px-2.5 py-1.5 rounded-lg bg-slate-800 border border-slate-700 text-white"
              />
              <button
                onClick={handleSendRequest}
                className="bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold text-xs px-3 py-1.5 rounded-lg"
              >
                Gửi
              </button>
            </div>
          </div>

          <button
            onClick={handleDisconnectLocal}
            className="w-full text-[11px] text-slate-400 hover:text-rose-400 pt-1"
          >
            Ngắt kết nối máy này để nhập mã khác
          </button>
        </div>
      )}
    </div>
  );
}

export default function AgentSimulatorWidget() {
  return (
    <div className="space-y-4">
      <SingleChildMachineCard slotNumber={1} defaultName="PC Phòng Học (Máy 1)" />
      <SingleChildMachineCard slotNumber={2} defaultName="Laptop Phòng Khách (Máy 2)" />
    </div>
  );
}
