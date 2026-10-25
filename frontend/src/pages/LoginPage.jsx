import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useApp } from "../context/AppContext";

export default function LoginPage() {
  const { saveLoginSession, fetchParentProfile, showToast } = useApp();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);

  const [childIdInput, setChildIdInput] = useState("1");
  const [childTokenInput, setChildTokenInput] = useState("");

  const handleLogin = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await fetch("/api/v1/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      const data = await res.json();
      if (!res.ok) {
        showToast(data.detail || "Sai email hoặc mật khẩu.", "error");
        setLoading(false);
        return;
      }
      saveLoginSession(data);
      await fetchParentProfile(data.access_token);
      navigate("/dashboard");
    } catch {
      showToast("Không thể kết nối máy chủ.", "error");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-md mx-auto mt-10 bg-white rounded-2xl shadow-sm border border-slate-200 p-6 space-y-5">
      <div className="text-center">
        <h1 className="text-xl font-bold text-slate-900">Đăng nhập Phụ huynh</h1>
        <p className="text-xs text-slate-500 mt-1">Quản lý máy tính của con</p>
      </div>

      <form onSubmit={handleLogin} className="space-y-3.5">
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Email</label>
          <input
            type="email"
            required
            placeholder="Nhập email của bạn"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full text-sm px-3.5 py-2.5 rounded-xl border border-slate-300"
          />
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Mật khẩu</label>
          <input
            type="password"
            required
            placeholder="Nhập mật khẩu"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full text-sm px-3.5 py-2.5 rounded-xl border border-slate-300"
          />
        </div>

        <button
          type="submit"
          disabled={loading}
          className="w-full bg-indigo-600 hover:bg-indigo-700 text-white font-bold text-sm py-3 rounded-xl transition"
        >
          {loading ? "Đang đăng nhập..." : "Đăng nhập"}
        </button>
      </form>

      <div className="text-center text-xs text-slate-600">
        Chưa có tài khoản?{" "}
        <Link to="/register" className="text-indigo-600 font-bold hover:underline">
          Đăng ký tài khoản mới
        </Link>
      </div>

      {/* Khu vực dành cho Con */}
      <div className="pt-4 border-t border-slate-200 space-y-2.5">
        <div className="text-xs font-bold text-emerald-800">🌱 Dành cho con (Xem thời gian dùng máy)</div>
        <div className="flex gap-2">
          <input
            type="number"
            min="1"
            value={childIdInput}
            onChange={(e) => setChildIdInput(e.target.value)}
            placeholder="ID (1)"
            className="w-20 text-xs px-2.5 py-2 rounded-xl border border-slate-300"
          />
          <input
            type="text"
            value={childTokenInput}
            onChange={(e) => setChildTokenInput(e.target.value)}
            placeholder="Nhập mã xem của con"
            className="flex-1 text-xs px-3 py-2 rounded-xl border border-slate-300"
          />
          <button
            type="button"
            onClick={() => {
              if (!childTokenInput.trim()) {
                showToast("Hãy nhập mã xem của con.", "error");
                return;
              }
              localStorage.setItem(
                "ogk_standalone_child",
                JSON.stringify({ id: Number(childIdInput), child_view_token: childTokenInput.trim() })
              );
              navigate(`/child-view?child_id=${childIdInput}&token=${encodeURIComponent(childTokenInput.trim())}`);
            }}
            className="bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs px-3.5 py-2 rounded-xl"
          >
            Xem
          </button>
        </div>
      </div>
    </div>
  );
}
