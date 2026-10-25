import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useApp } from "../context/AppContext";

export default function RegisterPage() {
  const { saveLoginSession, fetchParentProfile, showToast } = useApp();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);

  const handleRegister = async (e) => {
    e.preventDefault();
    if (password.length < 10) {
      showToast("Mật khẩu cần có ít nhất 10 ký tự.", "error");
      return;
    }
    setLoading(true);
    try {
      const regRes = await fetch("/api/v1/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ full_name: fullName, email, password }),
      });
      const regData = await regRes.json();
      if (!regRes.ok) {
        showToast(regData.detail || "Không thể đăng ký.", "error");
        setLoading(false);
        return;
      }

      const loginRes = await fetch("/api/v1/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      if (loginRes.ok) {
        const loginData = await loginRes.json();
        saveLoginSession(loginData);
        await fetchParentProfile(loginData.access_token);
        showToast("Đăng ký thành công!", "success");
        navigate("/dashboard");
      } else {
        navigate("/login");
      }
    } catch {
      showToast("Không thể kết nối máy chủ.", "error");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-md mx-auto mt-10 bg-white rounded-2xl shadow-sm border border-slate-200 p-6 space-y-5">
      <div className="text-center">
        <h1 className="text-xl font-bold text-slate-900">Tạo tài khoản Phụ huynh</h1>
        <p className="text-xs text-slate-500 mt-1">Điền thông tin bên dưới để bắt đầu</p>
      </div>

      <form onSubmit={handleRegister} className="space-y-3.5">
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Họ và tên</label>
          <input
            type="text"
            required
            placeholder="Ví dụ: Nguyễn Thị Mai"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            className="w-full text-sm px-3.5 py-2.5 rounded-xl border border-slate-300"
          />
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Email</label>
          <input
            type="email"
            required
            placeholder="Ví dụ: mai@email.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full text-sm px-3.5 py-2.5 rounded-xl border border-slate-300"
          />
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">
            Mật khẩu (tối thiểu 10 ký tự)
          </label>
          <input
            type="password"
            required
            minLength={10}
            placeholder="Nhập mật khẩu từ 10 ký tự trở lên"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full text-sm px-3.5 py-2.5 rounded-xl border border-slate-300"
          />
        </div>

        <button
          type="submit"
          disabled={loading}
          className="w-full bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-sm py-3 rounded-xl transition"
        >
          {loading ? "Đang tạo..." : "Đăng ký"}
        </button>
      </form>

      <div className="text-center text-xs text-slate-600">
        Đã có tài khoản?{" "}
        <Link to="/login" className="text-indigo-600 font-bold hover:underline">
          Đăng nhập
        </Link>
      </div>
    </div>
  );
}
