// File: src/pages/PoliciesPage.jsx
// Lịch tuần, quy tắc ứng dụng, lọc web
import { Plus, Lock, Edit3, Check } from 'lucide-react';
import WeeklyScheduleGrid from '../components/schedule/WeeklyScheduleGrid';
import AppRulesTable from '../components/policies/AppRulesTable';
import { AdvancedPolicyCard } from '../components/advanced/AdvancedFeatures';

export default function PoliciesPage({ data, onUpdateEntertainmentLimit, onUpdatePolicyField, customDomain, setCustomDomain, customAction, setCustomAction, customReason, setCustomReason, policyMessage, setPolicyMessage, editingCatId, setEditingCatId, editingCatReason, setEditingCatReason, editingDomainKey, setEditingDomainKey, editingDomainReason, setEditingDomainReason, quickReasons, screenTime, policies, handleSubmitDomain, handleSaveCategoryReason, handleSelectCategoryStatus, handleSaveDomainReason, handleToggleDomainAction, handleApplyPreset6To11, rawPolicy, onPatchPolicy }) {
  const baseLimit = screenTime.entertainmentBaseLimitMinutes ?? screenTime.entertainmentLimitMinutes;

  return (
        <div className="space-y-5">
          {/* MỤC F1: Thanh trượt Ngày thường / Cuối tuần & Bảng lưới 7 ngày x 48 khung 30 phút */}
          <WeeklyScheduleGrid
            weekdayLimit={policies.weeklyScheduleConfig?.weekdayLimit}
            weekendLimit={policies.weeklyScheduleConfig?.weekendLimit}
            weeklySchedule={policies.weeklyScheduleConfig?.weeklySchedule}
            onChange={({ weekdayLimit, weekendLimit, weeklySchedule }) => {
              onUpdatePolicyField('weeklyScheduleConfig', { weekdayLimit, weekendLimit, weeklySchedule });
            }}
          />

          <AdvancedPolicyCard key={rawPolicy?.version ?? 0} rawPolicy={rawPolicy} onPatchPolicy={onPatchPolicy} />

          {/* MỤC F2: Nút Preset 6-11 tuổi & Bảng kiểm soát ứng dụng (.exe) kèm SHA-256 */}
          <AppRulesTable
            appRules={policies.appRules || []}
            onApplyPreset6To11={handleApplyPreset6To11}
            onAddRule={(newRule) => {
              const currentRules = (policies.appRules || []).filter((r) => r.exeName !== newRule.exeName);
              onUpdatePolicyField(
                'appRules',
                [newRule, ...currentRules],
                `Thêm quy tắc ứng dụng "${newRule.exeName}" (SHA-256: ${newRule.sha256.slice(0, 8)}...) — Lý do: "${newRule.reason}"`
              );
            }}
            onRemoveRule={(ruleId, ruleObj) => {
              const currentRules = policies.appRules || [];
              onUpdatePolicyField(
                'appRules',
                currentRules.filter((r) => r.id !== ruleId),
                `Xóa quy tắc kiểm soát ứng dụng "${ruleObj?.exeName || ruleId}"`
              );
            }}
          />

          {/* Khối 1: Lọc web theo danh mục kèm Lý do giải thích cho con */}
          <div className="bg-white rounded-2xl p-5 md:p-6 border border-slate-200 shadow-2xs space-y-5">
            <div>
              <h2 className="text-lg md:text-xl font-bold text-slate-900">
                Lọc web theo danh mục & Lý do giải thích
              </h2>
              <p className="text-xs text-slate-500 mt-1">
                Mỗi danh mục đều đính kèm lý do rõ ràng để hiển thị trên máy của con khi con thắc mắc.
              </p>
            </div>

            <div className="divide-y divide-slate-100 border border-slate-200 rounded-xl overflow-hidden">
              {(data?.webCategories || []).map((cat) => (
                <div
                  key={cat.id}
                  className="p-4 bg-white hover:bg-slate-50/80 space-y-2.5"
                >
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                    <div>
                      <div className="font-bold text-sm text-slate-800">
                        {cat.name}
                      </div>
                      <div className="text-xs text-slate-500 mt-0.5 flex items-center gap-2 flex-wrap">
                        <span>
                          Lý do hiển thị cho con:{' '}
                          <strong className="text-slate-700">
                            "{cat.reason || 'Bảo vệ an toàn trên không gian mạng'}"
                          </strong>
                        </span>
                        <button
                          type="button"
                          onClick={() => {
                            setEditingCatId(cat.id);
                            setEditingCatReason(
                              cat.reason || 'Bảo vệ an toàn trên không gian mạng'
                            );
                          }}
                          className="inline-flex items-center gap-1 text-[11px] font-bold text-blue-600 hover:underline cursor-pointer"
                        >
                          <Edit3 className="w-3 h-3" /> Sửa lý do
                        </button>
                      </div>
                    </div>

                    <div className="inline-flex rounded-xl bg-slate-100 p-1 gap-1 w-full sm:w-auto shrink-0">
                      {[
                        { code: 'BLOCK', label: 'Chặn', activeClass: 'bg-rose-600 text-white' },
                        { code: 'ALLOW', label: 'Cho phép', activeClass: 'bg-emerald-600 text-white' },
                      ].map((btn) => (
                        <button
                          key={btn.code}
                          type="button"
                          onClick={() => handleSelectCategoryStatus(cat, btn.code)}
                          className={`flex-1 sm:flex-initial px-3 py-1.5 rounded-lg text-xs font-bold transition cursor-pointer ${
                            cat.status === btn.code
                              ? btn.activeClass
                              : 'text-slate-600 hover:bg-white'
                          }`}
                        >
                          {btn.label}
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* Form sửa lý do trực tiếp của danh mục */}
                  {editingCatId === cat.id && (
                    <form
                      onSubmit={(e) => handleSaveCategoryReason(e, cat)}
                      className="flex flex-wrap gap-2 pt-2"
                    >
                      <input
                        type="text"
                        value={editingCatReason}
                        onChange={(e) => setEditingCatReason(e.target.value)}
                        placeholder="Nhập lý do giải thích cho con..."
                        className="flex-1 min-w-[200px] px-3 py-1.5 rounded-lg border border-blue-300 bg-blue-50/30 text-xs"
                      />
                      <button
                        type="submit"
                        className="px-3 py-1.5 rounded-lg bg-blue-600 text-white text-xs font-bold flex items-center gap-1 cursor-pointer"
                      >
                        <Check className="w-3.5 h-3.5" /> Lưu lý do
                      </button>
                      <button
                        type="button"
                        onClick={() => setEditingCatId(null)}
                        className="px-3 py-1.5 rounded-lg bg-slate-100 text-slate-600 text-xs font-semibold cursor-pointer"
                      >
                        Hủy
                      </button>
                    </form>
                  )}
                </div>
              ))}
            </div>

            <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-between gap-3">
              <div>
                <div className="font-bold text-sm text-slate-800">
                  SafeSearch & YouTube Hạn chế
                </div>
                <div className="text-xs text-slate-500">
                  Khi một trang bị chặn, con thấy trang giải thích lý do mang tính giáo dục.
                </div>
              </div>
              <input
                type="checkbox"
                checked={Boolean(policies.safeSearch)}
                onChange={() =>
                  onUpdatePolicyField(
                    'safeSearch',
                    !policies.safeSearch,
                    `${!policies.safeSearch ? 'Bật' : 'Tắt'} chế độ SafeSearch & YouTube Hạn chế`
                  )
                }
                className="w-5 h-5 accent-blue-600 cursor-pointer shrink-0"
              />
            </div>
          </div>

          {/* Khối 2: Thêm & Quản lý Tên miền Chặn / Cho phép kèm Lý do */}
          <div className="bg-white rounded-2xl p-5 md:p-6 border border-slate-200 shadow-2xs space-y-5">
            <div>
              <h3 className="font-bold text-base text-slate-900">
                Thêm tên miền Chặn hoặc Cho phép (Kèm lý do cho con)
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Khi bạn thêm trang web vào danh sách Chặn hoặc Cho phép, lý do bạn nhập sẽ hiển thị minh bạch trên máy của con.
              </p>
            </div>

            <form onSubmit={handleSubmitDomain} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-12 gap-2.5">
                <div className="sm:col-span-5">
                  <label className="block text-[11px] font-bold text-slate-600 mb-1">
                    Tên miền trang web
                  </label>
                  <input
                    type="text"
                    placeholder="VD: gamevui.vn, scratch.mit.edu..."
                    value={customDomain}
                    onChange={(e) => setCustomDomain(e.target.value)}
                    required
                    className="w-full px-3.5 py-2 rounded-xl border border-slate-200 bg-white text-sm"
                  />
                </div>

                <div className="sm:col-span-4">
                  <label className="block text-[11px] font-bold text-slate-600 mb-1">
                    Hành động áp dụng
                  </label>
                  <select
                    value={customAction}
                    onChange={(e) => setCustomAction(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white text-sm font-semibold"
                  >
                    <option value="BLOCKED">🚫 Chặn trang web này</option>
                    <option value="ALLOWED">✅ Cho phép trang web này</option>
                  </select>
                </div>

                <div className="sm:col-span-3 flex items-end">
                  <button
                    type="submit"
                    className="w-full py-2 px-4 bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold rounded-xl flex items-center justify-center gap-1 cursor-pointer"
                  >
                    <Plus className="w-4 h-4" /> Lưu quy tắc
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-[11px] font-bold text-slate-600 mb-1">
                  Lý do {customAction === 'BLOCKED' ? 'chặn' : 'cho phép'} (hiển thị minh bạch trên máy của con)
                </label>
                <input
                  type="text"
                  placeholder={
                    customAction === 'BLOCKED'
                      ? 'Nhập lý do chặn (VD: Tránh xao nhãng trong giờ học bài)...'
                      : 'Nhập lý do cho phép (VD: Trang học lập trình cô giáo giao)...'
                  }
                  value={customReason}
                  onChange={(e) => setCustomReason(e.target.value)}
                  className="w-full px-3.5 py-2 rounded-xl border border-slate-200 bg-white text-sm"
                />

                {/* Hàng nút gợi ý lý do nhanh */}
                <div className="flex flex-wrap items-center gap-1.5 mt-2">
                  <span className="text-[11px] text-slate-400 font-semibold">
                    Gợi ý nhanh:
                  </span>
                  {quickReasons.map((sample, sIdx) => (
                    <button
                      key={sIdx}
                      type="button"
                      onClick={() => setCustomReason(sample)}
                      className="text-[11px] px-2.5 py-1 rounded-full bg-white border border-slate-200 text-slate-600 hover:bg-blue-50 hover:text-blue-700 hover:border-blue-200 transition cursor-pointer"
                    >
                      + {sample}
                    </button>
                  ))}
                </div>
              </div>
            </form>

            {policyMessage && (
              <div
                className={`p-3 rounded-xl text-xs font-semibold flex items-center justify-between gap-2 ${
                  policyMessage.type === 'error'
                    ? 'bg-rose-50 text-rose-700 border border-rose-200'
                    : 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                }`}
              >
                <span>{policyMessage.text}</span>
                <button
                  type="button"
                  onClick={() => setPolicyMessage(null)}
                  className="opacity-60 hover:opacity-100 cursor-pointer"
                >
                  ✕
                </button>
              </div>
            )}

            {/* Danh sách các tên miền đang Chặn / Cho phép */}
            <div className="space-y-2.5">
              <div className="text-xs font-bold uppercase text-slate-400">
                Danh sách tên miền đang áp dụng ({(data?.dnsRecentEvents || []).length})
              </div>
              <div className="space-y-2">
                {(data?.dnsRecentEvents || []).map((item, idx) => {
                  const rowKey = `${item.domain}-${idx}`;
                  return (
                    <div
                      key={rowKey}
                      className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80 space-y-2"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="font-bold text-sm text-slate-900">
                            {item.domain}
                          </span>
                          <span
                            className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                              item.action === 'BLOCKED'
                                ? 'bg-rose-100 text-rose-700'
                                : item.action === 'SAFESEARCH'
                                ? 'bg-amber-100 text-amber-700'
                                : 'bg-emerald-100 text-emerald-700'
                            }`}
                          >
                            {item.action === 'BLOCKED'
                              ? 'Đang chặn'
                              : item.action === 'SAFESEARCH'
                              ? 'SafeSearch'
                              : 'Đang cho phép'}
                          </span>
                        </div>

                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => {
                              setEditingDomainKey(rowKey);
                              setEditingDomainReason(item.reason || '');
                            }}
                            className="px-2.5 py-1 rounded-lg bg-white border border-slate-200 text-slate-700 text-xs font-semibold hover:bg-slate-100 cursor-pointer flex items-center gap-1"
                          >
                            <Edit3 className="w-3 h-3 text-blue-600" /> Sửa lý do
                          </button>
                          <button
                            type="button"
                            onClick={() => handleToggleDomainAction(item, rowKey)}
                            className={`px-2.5 py-1 rounded-lg text-xs font-bold cursor-pointer ${
                              item.action === 'BLOCKED'
                                ? 'bg-emerald-50 text-emerald-700 border border-emerald-200 hover:bg-emerald-100'
                                : 'bg-rose-50 text-rose-700 border border-rose-200 hover:bg-rose-100'
                            }`}
                          >
                            {item.action === 'BLOCKED' ? 'Đổi sang Cho phép' : 'Đổi sang Chặn'}
                          </button>
                        </div>
                      </div>

                      <div className="text-xs text-slate-600">
                        <span className="text-slate-400">Lý do: </span>
                        <strong>{item.reason}</strong>
                        <span className="text-slate-400"> • Người đặt: {item.ruleBy || data?.parent?.name}</span>
                      </div>

                      {editingDomainKey === rowKey && (
                        <form
                          onSubmit={(e) => handleSaveDomainReason(e, item)}
                          className="flex flex-wrap gap-2 pt-1"
                        >
                          <input
                            type="text"
                            value={editingDomainReason}
                            onChange={(e) => setEditingDomainReason(e.target.value)}
                            placeholder="Nhập lý do mới..."
                            className="flex-1 min-w-[200px] px-3 py-1.5 rounded-lg border border-blue-300 bg-white text-xs"
                          />
                          <button
                            type="submit"
                            className="px-3 py-1.5 rounded-lg bg-blue-600 text-white text-xs font-bold cursor-pointer"
                          >
                            Lưu lý do
                          </button>
                          <button
                            type="button"
                            onClick={() => setEditingDomainKey(null)}
                            className="px-3 py-1.5 rounded-lg bg-slate-200 text-slate-700 text-xs font-semibold cursor-pointer"
                          >
                            Hủy
                          </button>
                        </form>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>

            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-500 flex items-center gap-2">
              <Lock className="w-4 h-4 text-emerald-600 shrink-0" />
              <span>
                Các cổng thông tin trường học và tổng đài bảo vệ trẻ em (
                {(policies.whitelistProtected || ['chinhphu.vn', '111.vn', '.edu.vn']).join(', ')}
                ) luôn được miễn trừ chặn vĩnh viễn.
              </span>
            </div>
          </div>

          {/* Khối 3: Giới hạn thời gian & Giờ giới nghiêm */}
          <div className="bg-white rounded-2xl p-5 md:p-6 border border-slate-200 shadow-2xs space-y-5">
            <h3 className="font-bold text-base text-slate-900">
              Giới hạn thời gian & Giờ giới nghiêm
            </h3>

            <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
              <div className="flex justify-between items-center mb-2">
                <span className="text-sm font-semibold text-slate-700">
                  Giới hạn giải trí hôm nay
                  <span className="ml-1.5 text-[11px] font-medium text-slate-400">
                    ({new Date().getDay() === 0 || new Date().getDay() === 6 ? 'hôm nay là cuối tuần' : 'hôm nay là ngày thường'})
                  </span>
                </span>
                <span className="text-sm font-extrabold text-blue-600">
                  {baseLimit} phút
                </span>
              </div>
              <input
                type="range"
                min="5"
                max="240"
                step="5"
                value={Math.min(240, Math.max(5, baseLimit))}
                onChange={(e) => onUpdateEntertainmentLimit(Number(e.target.value))}
                className="w-full accent-blue-600 cursor-pointer"
              />
              <div className="mt-2.5 flex flex-wrap items-center gap-2 text-xs text-slate-600">
                <label htmlFor="limit-minutes" className="font-semibold">
                  Hoặc nhập số phút chính xác:
                </label>
                <input
                  id="limit-minutes"
                  type="number"
                  min="1"
                  max="1440"
                  step="1"
                  value={baseLimit}
                  onChange={(e) => {
                    const minutes = Math.round(Number(e.target.value));
                    if (Number.isFinite(minutes) && minutes >= 1 && minutes <= 1440) {
                      onUpdateEntertainmentLimit(minutes);
                    }
                  }}
                  className="w-24 px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white text-sm font-bold text-slate-800"
                />
                <span>phút (từ 1 đến 1440)</span>
              </div>
              {screenTime.entertainmentExtraMinutes > 0 && (
                <p className="mt-2 text-[11px] font-semibold text-emerald-700">
                  Hôm nay Bố/Mẹ đã cho thêm +{screenTime.entertainmentExtraMinutes} phút, nên con được dùng tổng cộng{' '}
                  {screenTime.entertainmentLimitMinutes} phút. Số cho thêm chỉ áp dụng trong hôm nay.
                </p>
              )}
            </div>

            <label className="flex items-start gap-3 p-3.5 rounded-xl bg-slate-50 border border-slate-200 cursor-pointer">
              <input
                type="checkbox"
                checked={policies.curfewEnabled !== false}
                onChange={(e) => onUpdatePolicyField('curfewEnabled', e.target.checked)}
                className="mt-0.5 w-4 h-4 accent-blue-600"
              />
              <span>
                <span className="block text-sm font-semibold text-slate-700">Bật giờ giới nghiêm</span>
                <span className="block text-[11px] text-slate-500">
                  Trong khung giờ dưới đây máy của con tự khóa (không ân hạn); trước đó con nhận nhắc còn 10, 5 và 1 phút.
                  Tắt thì chỉ còn giới hạn theo ngày và lưới lịch tuần.
                </span>
              </span>
            </label>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                <label className="block text-xs text-slate-500 font-semibold mb-1">
                  Giờ giới nghiêm — Bắt đầu lúc
                </label>
                <input
                  type="time"
                  value={policies.curfewStart}
                  onChange={(e) =>
                    onUpdatePolicyField(
                      'curfewStart',
                      e.target.value,
                      `Đổi giờ bắt đầu giới nghiêm thành ${e.target.value}`
                    )
                  }
                  className="w-full font-bold text-base text-slate-800 bg-transparent outline-none"
                />
              </div>
              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                <label className="block text-xs text-slate-500 font-semibold mb-1">
                  Kết thúc lúc (sáng hôm sau)
                </label>
                <input
                  type="time"
                  value={policies.curfewEnd}
                  onChange={(e) =>
                    onUpdatePolicyField(
                      'curfewEnd',
                      e.target.value,
                      `Đổi giờ kết thúc giới nghiêm thành ${e.target.value}`
                    )
                  }
                  className="w-full font-bold text-base text-slate-800 bg-transparent outline-none"
                />
              </div>
            </div>
          </div>
        </div>
  );
}
