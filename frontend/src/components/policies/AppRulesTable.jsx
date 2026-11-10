// File: frontend/src/components/AppRulesTable.jsx
import { useState } from 'react';
import {
  Plus,
  Trash2,
  FileCode2,
  CheckCircle2,
  Copy,
  Check,
} from 'lucide-react';

export default function AppRulesTable({
  appRules = [],
  onApplyPreset6To11,
  onAddRule,
  onRemoveRule,
}) {
  const [exeName, setExeName] = useState('');
  const [appName, setAppName] = useState('');
  const [category, setCategory] = useState('GAME');
  const [action, setAction] = useState('BLOCKED');
  const [sha256, setSha256] = useState('');
  const [reason, setReason] = useState('');

  const [presetAppliedBanner, setPresetAppliedBanner] = useState(false);
  const [copiedId, setCopiedId] = useState(null);

  const [formError, setFormError] = useState('');

  const rulesList = Array.isArray(appRules) ? appRules : [];

  // 1. Xử lý bấm nút Áp dụng nhanh chính sách mặc định cho trẻ 6-11 tuổi
  const handleTriggerPreset = () => {
    // Chỉ gửi nhóm tuổi: backend tự áp đúng bộ danh mục qua `apply_age_preset` (FE-07)
    const presetConfig = {
      ageGroup: '6-11',
      summaryText:
        'Đã áp dụng gói 6–11 tuổi: Chặn Mạng xã hội, Trò chơi, Nội dung không phù hợp; Mở Giáo dục & Giải trí phù hợp lứa tuổi.',
    };

    if (typeof onApplyPreset6To11 === 'function') {
      onApplyPreset6To11(presetConfig);
    }
    setPresetAppliedBanner(true);
  };

  // 2. Xử lý thêm quy tắc kiểm soát file .exe mới
  const handleSubmitNewRule = (e) => {
    e.preventDefault();
    const rawExe = exeName.trim().toLowerCase();
    if (!rawExe) return;

    const formattedExe = rawExe.endsWith('.exe') ? rawExe : `${rawExe}.exe`;
    // FE-06: không tự sinh hash giả. Để trống thì agent chỉ nhận diện theo tên file.
    const finalSha256 = sha256.trim().toLowerCase();
    if (finalSha256 && !/^[0-9a-f]{64}$/.test(finalSha256)) {
      setFormError('Mã băm phải để trống hoặc gồm đúng 64 ký tự (0-9, a-f).');
      return;
    }
    setFormError('');

    const newRule = {
      id: 'rule_' + Date.now(),
      exeName: formattedExe,
      appName: appName.trim() || formattedExe.replace('.exe', '').toUpperCase(),
      category,
      action,
      sha256: finalSha256,
      reason:
        reason.trim() ||
        (action === 'BLOCKED'
          ? 'Chặn thực thi theo chính sách an toàn của Phụ huynh'
          : action === 'LIMIT'
          ? 'Giới hạn thời gian sử dụng trong ngày'
          : 'Cho phép chạy phục vụ học tập'),
    };

    if (typeof onAddRule === 'function') {
      onAddRule(newRule);
    }

    setExeName('');
    setAppName('');
    setSha256('');
    setReason('');
  };

  // 3. Xử lý xóa quy tắc
  const handleDeleteRule = (ruleId, ruleObj) => {
    if (typeof onRemoveRule === 'function') {
      onRemoveRule(ruleId, ruleObj);
    }
  };

  const handleCopyHash = (id, hashValue) => {
    if (navigator?.clipboard) {
      navigator.clipboard.writeText(hashValue);
    }
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 1500);
  };

  const renderCategoryBadge = (cat) => {
    switch (cat) {
      case 'GAME':
        return (
          <span className="px-2 py-0.5 rounded-md text-xs font-bold bg-purple-50 text-purple-700 border border-purple-200">
            Trò chơi
          </span>
        );
      case 'SOCIAL':
        return (
          <span className="px-2 py-0.5 rounded-md text-xs font-bold bg-pink-50 text-pink-700 border border-pink-200">
            Mạng xã hội
          </span>
        );
      case 'EDUCATION':
        return (
          <span className="px-2 py-0.5 rounded-md text-xs font-bold bg-blue-50 text-blue-700 border border-blue-200">
            Giáo dục
          </span>
        );
      case 'INAPPROPRIATE':
        return (
          <span className="px-2 py-0.5 rounded-md text-xs font-bold bg-slate-100 text-slate-900 border border-slate-200">
            Không phù hợp
          </span>
        );
      case 'AGE_ENTERTAINMENT':
        return (
          <span className="px-2 py-0.5 rounded-md text-xs font-bold bg-teal-50 text-teal-700 border border-teal-200">
            Giải trí lứa tuổi
          </span>
        );
      default:
        return (
          <span className="px-2 py-0.5 rounded-md text-xs font-bold bg-slate-100 text-slate-700 border border-slate-200">
            Hệ thống / Khác
          </span>
        );
    }
  };

  const renderActionBadge = (act) => {
    if (act === 'BLOCKED' || act === 'BLOCK') {
      return (
        <span className="px-2.5 py-1 rounded-md text-xs font-bold bg-slate-100 text-slate-900 border border-slate-200">
          Chặn (.exe)
        </span>
      );
    }
    if (act === 'LIMIT') {
      return (
        <span className="px-2.5 py-1 rounded-full text-xs font-bold bg-amber-50 text-amber-700 border border-amber-200">
          Giới hạn giờ
        </span>
      );
    }
    return (
      <span className="px-2.5 py-1 rounded-full text-xs font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
        Cho phép
      </span>
    );
  };

  return (
    <div className="bg-white rounded-2xl p-5 md:p-6 border border-slate-200 shadow-2xs space-y-6">
      {/* TIÊU ĐỀ & NÚT ÁP DỤNG NHANH CHÍNH SÁCH 6-11 TUỔI */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 pb-5 border-b border-slate-100">
        <div>
          <h3 className="text-lg font-bold text-slate-900">
            Danh sách Kiểm soát Ứng dụng (.exe) & Gói Chính sách Độ tuổi
          </h3>
        </div>

        {/* NÚT BẮT BUỘC: Áp dụng nhanh chính sách mặc định cho trẻ 6–11 tuổi */}
        <button
          type="button"
          onClick={handleTriggerPreset}
          className="inline-flex h-9 items-center justify-center gap-2 px-3.5 rounded-lg bg-slate-900 hover:bg-slate-900/80 text-white text-sm font-medium transition-[background-color,scale] active:scale-[0.97] cursor-pointer shrink-0"
        >
          <span>Áp dụng nhanh chính sách mặc định cho trẻ 6–11 tuổi</span>
        </button>
      </div>

      {/* THÔNG BÁO MÔ TẢ CHI TIẾT KHI BẤM NÚT PRESET 6-11 TUỔI */}
      <div className="p-4 rounded-xl bg-indigo-50/70 border border-indigo-200/80 space-y-2">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <div className="text-xs font-bold text-indigo-950 flex items-center gap-1.5">
            <CheckCircle2 className="w-4 h-4 text-indigo-600 shrink-0" />
            Cấu hình chuẩn Gói 6–11 tuổi (Lứa tuổi Tiểu học):
          </div>
          {presetAppliedBanner && (
            <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-100 text-emerald-800 border border-emerald-300">
              Đã kích hoạt chính sách 6–11 tuổi
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs pt-1">
          <div className="p-2.5 rounded-lg bg-white border border-slate-200 flex items-center justify-between">
            <span className="text-slate-700 font-medium">
              Mạng xã hội, Trò chơi, Nội dung không phù hợp
            </span>
            <span className="px-2 py-0.5 rounded text-xs font-bold bg-slate-100 text-slate-900">
              Tự động Chặn
            </span>
          </div>
          <div className="p-2.5 rounded-lg bg-white border border-emerald-200/80 flex items-center justify-between">
            <span className="text-slate-700 font-medium">
              Giáo dục & Giải trí phù hợp lứa tuổi
            </span>
            <span className="px-2 py-0.5 rounded text-xs font-bold bg-emerald-50 text-emerald-700">
              Tự động Mở
            </span>
          </div>
        </div>
      </div>


      {/* FORM THÊM QUY TẮC KIỂM SOÁT ỨNG DỤNG (.EXE) MỚI */}
      <form
        onSubmit={handleSubmitNewRule}
        className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3"
      >
        <div className="text-xs font-bold text-slate-700 uppercase tracking-wider">
          + Thêm quy tắc kiểm soát tệp thực thi (.exe)
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-12 gap-2.5">
          <div className="sm:col-span-3">
            <label className="block text-xs font-bold text-slate-600 mb-1">
              Tên tệp chương trình (.exe) *
            </label>
            <input
              type="text"
              required
              placeholder="game.exe"
              value={exeName}
              onChange={(e) => setExeName(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white text-xs font-mono"
            />
          </div>

          <div className="sm:col-span-3">
            <label className="block text-xs font-bold text-slate-600 mb-1">
              Tên hiển thị ứng dụng
            </label>
            <input
              type="text"
              placeholder=""
              value={appName}
              onChange={(e) => setAppName(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white text-xs"
            />
          </div>

          <div className="sm:col-span-3">
            <label className="block text-xs font-bold text-slate-600 mb-1">
              Danh mục
            </label>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white text-xs font-semibold"
            >
              <option value="GAME">Trò chơi</option>
              <option value="SOCIAL">Mạng xã hội</option>
              <option value="EDUCATION">Giáo dục & Học tập</option>
              <option value="AGE_ENTERTAINMENT">Giải trí phù hợp lứa tuổi</option>
              <option value="INAPPROPRIATE">Không phù hợp lứa tuổi</option>
            </select>
          </div>

          <div className="sm:col-span-3">
            <label className="block text-xs font-bold text-slate-600 mb-1">
              Chính sách áp dụng
            </label>
            <select
              value={action}
              onChange={(e) => setAction(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white text-xs font-semibold"
            >
              <option value="BLOCKED">Chặn chạy (.exe)</option>
              <option value="LIMIT">⏳ Giới hạn theo giờ giải trí</option>
              <option value="ALLOWED">Cho phép chạy</option>
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-12 gap-2.5 items-end">
          <div className="sm:col-span-5">
            <label className="block text-xs font-bold text-slate-600 mb-1">
              Mã băm của tệp (không bắt buộc)
            </label>
            <input
              type="text"
              placeholder=""
              value={sha256}
              onChange={(e) => setSha256(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white text-xs font-mono"
            />
          </div>

          <div className="sm:col-span-5">
            <label className="block text-xs font-bold text-slate-600 mb-1">
              Lý do giải thích minh bạch cho con
            </label>
            <input
              type="text"
              placeholder=""
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white text-xs"
            />
          </div>

          <div className="sm:col-span-2">
            <button
              type="submit"
              className="w-full py-2 px-3 bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold rounded-xl flex items-center justify-center gap-1 cursor-pointer"
            >
              <Plus className="w-4 h-4" /> Thêm (.exe)
            </button>
          </div>
        </div>
        {formError && (
          <p className="text-xs font-semibold text-rose-600">{formError}</p>
        )}
      </form>

      {/* BẢNG DANH SÁCH KIỂM SOÁT ỨNG DỤNG (.EXE) KÈM CỘT MÃ BĂM SHA-256 */}
      <div className="overflow-x-auto border border-slate-200 rounded-xl">
        <table className="w-full text-left border-collapse text-sm">
          <thead>
            <tr className="border-b border-slate-200 text-xs text-slate-400 uppercase bg-slate-50">
              <th className="py-3 px-4">Tệp thực thi (.exe)</th>
              <th className="py-3 px-4">Danh mục</th>
              <th className="py-3 px-4">
                <div>Mã băm</div>
              </th>
              <th className="py-3 px-4">Lý do hiển thị cho con</th>
              <th className="py-3 px-4">Trạng thái</th>
              <th className="py-3 px-4 text-right">Thao tác</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rulesList.length === 0 ? (
              <tr>
                <td
                  colSpan={6}
                  className="py-8 text-center text-xs text-slate-400"
                >
                  Chưa có quy tắc ứng dụng (.exe) nào trong danh sách.
                </td>
              </tr>
            ) : (
              rulesList.map((rule) => {
                const hashStr = String(rule.sha256 || '');
                const shortHash =
                  hashStr.length > 20
                    ? `${hashStr.slice(0, 10)}...${hashStr.slice(-8)}`
                    : hashStr;

                return (
                  <tr key={rule.id || rule.exeName} className="hover:bg-slate-50/90">
                    <td className="py-3.5 px-4">
                      <div className="flex items-center gap-2.5">
                        <div className="w-8 h-8 rounded-lg bg-slate-100 text-slate-600 flex items-center justify-center shrink-0">
                          <FileCode2 className="w-4 h-4" />
                        </div>
                        <div>
                          <div className="font-mono font-bold text-xs text-slate-900">
                            {rule.exeName}
                          </div>
                          <div className="text-xs text-slate-400">
                            {rule.appName}
                          </div>
                        </div>
                      </div>
                    </td>

                    <td className="py-3.5 px-4">
                      {renderCategoryBadge(rule.category)}
                    </td>

                    <td className="py-3.5 px-4">
                      {hashStr ? (
                        <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-100 border border-slate-200 font-mono text-xs text-slate-700">
                          <span title={hashStr}>{shortHash}</span>
                          <button
                            type="button"
                            onClick={() =>
                              handleCopyHash(rule.id || rule.exeName, hashStr)
                            }
                            title="Sao chép mã băm"
                            className="text-slate-400 hover:text-blue-600 cursor-pointer"
                          >
                            {copiedId === (rule.id || rule.exeName) ? (
                              <Check className="w-3.5 h-3.5 text-emerald-600" />
                            ) : (
                              <Copy className="w-3.5 h-3.5" />
                            )}
                          </button>
                        </div>
                      ) : (
                        <span
                          className="text-xs text-slate-400"
                          title="Chưa có mã băm của tệp: máy con chỉ nhận diện theo tên tệp, đổi tên tệp có thể lách được"
                        >
                          Chưa có mã băm (chỉ khớp theo tên)
                        </span>
                      )}
                    </td>

                    <td className="py-3.5 px-4 text-xs text-slate-600 max-w-[220px]">
                      {rule.reason || 'Bảo vệ an toàn thiết bị'}
                    </td>

                    <td className="py-3.5 px-4">
                      {renderActionBadge(rule.action)}
                    </td>

                    <td className="py-3.5 px-4 text-right">
                      <button
                        type="button"
                        onClick={() => handleDeleteRule(rule.id, rule)}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition cursor-pointer"
                        title="Xóa quy tắc ứng dụng này"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}