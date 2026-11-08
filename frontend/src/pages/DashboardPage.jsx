// File: src/pages/DashboardPage.jsx
// Trang tổng quan
import { Bell, Sliders, Laptop, Clock, BookOpen } from 'lucide-react';
import { Doughnut } from '../components/charts/LazyCharts';
import { FocusCard } from '../components/advanced/AdvancedFeatures';

export default function DashboardPage({ data, onToggleDeviceLock, onAddTime, replyInputs, setReplyInputs, screenTime, totalUsedMinutes, remainingEntertainment, studyPercent, policies, maxWeeklyMinutes, overviewGaugeData, triggerApproveWithReason, triggerRejectWithReason, handleSelectRoute, childId, onNotify }) {
  return (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className={`text-xl md:text-2xl font-bold text-slate-900`}>
                Trang tổng quan — {data?.child?.name}
              </h2>
              <p className="text-xs md:text-sm text-slate-500 mt-0.5">
                Thiết bị <strong>{data?.child?.device?.name}</strong> đang{' '}
                {data?.child?.device?.isOnline ? 'hoạt động công khai' : 'ngoại tuyến'}.
              </p>
              {data?.child?.device?.isOnline && data?.child?.device?.enforcing === false && (
                <p className="mt-2 text-xs font-semibold text-amber-800 bg-amber-50 border border-amber-200 rounded-lg px-3 py-2 max-w-xl">
                  Máy của con đang chạy ở <strong>chế độ thử</strong>: OpenGuard Kids chỉ nhắc và giải thích, chưa khóa
                  máy hay tắt ứng dụng thật. Khi cài đặt chính thức (dịch vụ Windows) hoặc chạy với <code>--enforce</code>,
                  các giới hạn giờ, giờ giới nghiêm và chặn ứng dụng mới có hiệu lực thật.
                </p>
              )}
            </div>
            <button
              onClick={() => handleSelectRoute('/policies')}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-white border border-slate-200 hover:bg-slate-50 text-xs font-semibold text-slate-700 shadow-2xs cursor-pointer"
            >
              <Sliders className="w-3.5 h-3.5 text-amber-600" /> Quản lý Chặn / Cho phép web
            </button>
          </div>

          <FocusCard childId={childId} onNotify={onNotify} isOnline={data?.child?.device?.isOnline} />

          {/* Banner khi có yêu cầu chờ duyệt */}
          {data?.child?.pendingRequest && (
            <div className="bg-white border border-rose-200 rounded-2xl p-4 space-y-3 shadow-2xs">
              <div className="flex items-start sm:items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-blue-50 text-blue-700 flex items-center justify-center shrink-0">
                  <Bell className="w-5 h-5 animate-bounce" />
                </div>
                <div className="flex-1">
                  <div className="flex items-center gap-2">
                    <span className="text-[11px] font-bold px-2 py-0.5 rounded-full bg-rose-50 text-rose-600">
                      Yêu cầu mới từ con
                    </span>
                    <span className="text-xs text-slate-400">
                      {data.child.pendingRequest.createdAt}
                    </span>
                  </div>
                  <p className="font-bold text-slate-800 text-sm mt-1">
                    {data.child.name} ({data.child.pendingRequest.title || data.child.pendingRequest.value}):{' '}
                    <span className="font-normal text-slate-600 italic">
                      "{data.child.pendingRequest.reason}"
                    </span>
                  </p>
                </div>
              </div>

              <div className="pt-2 border-t border-rose-100 flex flex-col sm:flex-row gap-2">
                <input
                  type="text"
                  value={replyInputs[data.child.pendingRequest.id] || ''}
                  onChange={(e) =>
                    setReplyInputs((prev) => ({
                      ...prev,
                      [data.child.pendingRequest.id]: e.target.value,
                    }))
                  }
                  placeholder="Nhập lý do duyệt hoặc từ chối gửi cho con (VD: Mẹ cho thêm 15p để nộp bài nhé)..."
                  className="flex-1 px-3.5 py-2 rounded-xl border border-slate-200 bg-slate-50 text-xs"
                />
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => triggerApproveWithReason(data.child.pendingRequest.id)}
                    className="flex-1 sm:flex-initial px-3.5 py-2 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold rounded-xl transition cursor-pointer"
                  >
                    Duyệt yêu cầu
                  </button>
                  <button
                    type="button"
                    onClick={() => triggerRejectWithReason(data.child.pendingRequest.id)}
                    className="flex-1 sm:flex-initial px-3.5 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-bold rounded-xl transition cursor-pointer"
                  >
                    Từ chối
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* HÀNG 3 THẺ TỔNG QUAN */}
          <div className={`grid grid-cols-1 lg:grid-cols-3 gap-6`}>
            {/* Thẻ 1: Thời gian giải trí */}
            <div className="bg-white rounded-2xl p-5 md:p-6 border border-slate-200 shadow-2xs flex flex-col justify-between">
              <div className="flex items-start justify-between">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-blue-50 text-blue-700 flex items-center justify-center">
                    <Clock className="w-5 h-5" />
                  </div>
                  <div>
                    <h3 className="font-bold text-sm text-slate-800">
                      Thời gian giải trí
                    </h3>
                    <p className="text-xs text-slate-400">Giới hạn mỗi ngày</p>
                  </div>
                </div>
                <span className="text-[11px] font-semibold px-2.5 py-1 rounded-full bg-slate-100 text-slate-600">
                  Còn {remainingEntertainment}p
                </span>
              </div>

              <div className="relative w-36 h-36 md:w-40 md:h-40 mx-auto my-4 flex items-center justify-center">
                <Doughnut
                  data={overviewGaugeData}
                  options={{ plugins: { legend: { display: false } } }}
                />
                <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
                  <span className="text-2xl font-extrabold text-blue-600">
                    {screenTime.entertainmentUsedMinutes}p
                  </span>
                  <span className="text-[11px] text-slate-400">
                    / {screenTime.entertainmentLimitMinutes} phút
                  </span>
                  {screenTime.entertainmentExtraMinutes > 0 && (
                    <span className="text-[10px] font-semibold text-emerald-600">
                      gồm +{screenTime.entertainmentExtraMinutes} phút Bố/Mẹ cho thêm
                    </span>
                  )}
                </div>
              </div>

              <div className="pt-3 border-t border-slate-100 flex items-center justify-between text-xs">
                <span className="text-slate-400">Trạng thái sử dụng</span>
                <span className="font-bold text-blue-600">
                  {remainingEntertainment > 0 ? 'Trong giới hạn' : 'Đã hết giờ'}
                </span>
              </div>
            </div>

            {/* Thẻ 2: Thời gian học tập */}
            <div className="bg-white rounded-2xl p-5 md:p-6 border border-slate-200 shadow-2xs flex flex-col justify-between">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-blue-50 text-blue-700 flex items-center justify-center">
                  <BookOpen className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="font-bold text-sm text-slate-800">
                    Thời gian học tập & Dùng máy
                  </h3>
                  <p className="text-xs text-slate-400">Tiến độ hoạt động hôm nay</p>
                </div>
              </div>

              <div className="my-5">
                <div className="flex items-baseline justify-between">
                  <span className="text-3xl font-extrabold text-slate-900">
                    {screenTime.studyUsedMinutes}p
                  </span>
                  <span className="text-xs text-slate-400">
                    / {totalUsedMinutes} phút tổng cộng
                  </span>
                </div>

                <div className="w-full h-4 bg-slate-100 rounded-full overflow-hidden mt-3 p-0.5">
                  <div
                    className="h-full bg-emerald-500 rounded-full text-[10px] font-bold text-white flex items-center justify-center transition-all duration-300"
                    style={{ width: `${Math.max(12, studyPercent)}%` }}
                  />
                </div>
              </div>

              <div className="space-y-2 pt-3 border-t border-slate-100 text-xs">
                <div className="flex justify-between">
                  <span className="text-slate-500">Học tập (Không giới hạn)</span>
                  <span className="font-bold text-emerald-600">
                    {screenTime.studyUsedMinutes} phút
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500">Giải trí đã dùng</span>
                  <span className="font-bold text-amber-600">
                    {screenTime.entertainmentUsedMinutes} phút
                  </span>
                </div>
              </div>
            </div>

            {/* Thẻ 3: Trạng thái thiết bị */}
            <div className="bg-slate-50/90 rounded-2xl p-5 md:p-6 border border-slate-200 shadow-2xs flex flex-col justify-between">
              <div className="flex items-start justify-between">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-blue-50 text-blue-700 flex items-center justify-center">
                    <Laptop className="w-5 h-5" />
                  </div>
                  <div>
                    <h3 className="font-bold text-sm text-slate-800">
                      Thiết bị đang kết nối
                    </h3>
                    <p className="text-xs text-slate-400">{data?.child?.name}</p>
                  </div>
                </div>
                <div className="flex flex-col items-end gap-1.5 shrink-0">
                  <button
                    onClick={onToggleDeviceLock}
                    className={`text-[11px] font-semibold px-2.5 py-1 rounded-full border cursor-pointer ${
                      data?.child?.device?.isLocked
                        ? 'bg-emerald-50 border-emerald-200 text-emerald-700 hover:bg-emerald-100'
                        : 'bg-rose-50 border-rose-200 text-rose-700 hover:bg-rose-100'
                    }`}
                  >
                    {data?.child?.device?.isLocked ? 'Mở khóa máy' : 'Khóa máy ngay'}
                  </button>
                  <button
                    onClick={() => onAddTime(15)}
                    className="text-[11px] font-semibold px-2.5 py-1 rounded-full border cursor-pointer bg-amber-50 border-amber-200 text-amber-700 hover:bg-amber-100"
                  >
                    +15 phút
                  </button>
                </div>
              </div>

              <div className="my-4 p-4 rounded-xl bg-white border border-slate-200/80">
                <div className="text-xs text-slate-400">Tên máy tính của con</div>
                <div className="text-xl md:text-2xl font-extrabold text-slate-900 tracking-tight mt-0.5">
                  {data?.child?.device?.name}
                </div>
                <div className="mt-2 inline-flex items-center gap-1.5 text-xs font-semibold">
                  <span
                    className={`w-2 h-2 rounded-full ${
                      data?.child?.device?.isOnline ? 'bg-emerald-500' : 'bg-rose-500'
                    }`}
                  />
                  <span
                    className={
                      data?.child?.device?.isOnline
                        ? 'text-emerald-700'
                        : 'text-rose-600'
                    }
                  >
                    {data?.child?.device?.isOnline
                      ? `Đang trực tuyến (${data?.child?.device?.lastSeen})`
                      : `Ngoại tuyến (${data?.child?.device?.lastSeen})`}
                  </span>
                </div>
              </div>

              <div className="pt-3 border-t border-slate-200/80 flex items-center justify-between text-xs">
                <span className="text-slate-500">Giờ giới nghiêm ban đêm</span>
                <span className="font-bold text-slate-800">
                  {policies.curfewEnabled === false ? (
                    <span className="font-semibold text-slate-400">Đang tắt</span>
                  ) : (
                    <>
                      {policies.curfewStart} – {policies.curfewEnd}
                    </>
                  )}
                </span>
              </div>
            </div>
          </div>

          {/* HÀNG DƯỚI: BIỂU ĐỒ TUẦN & KHUNG GIỜ ĐƯỢC PHÉP */}
          <div className={`grid grid-cols-1 lg:grid-cols-12 gap-6`}>
            <div className={`lg:col-span-7 bg-white rounded-2xl p-5 md:p-6 border border-slate-200 shadow-2xs`}>
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 className="font-bold text-sm text-slate-800 uppercase tracking-wider">
                    Thời gian dùng máy trong tuần
                  </h3>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Tổng hợp số phút sử dụng qua các ngày
                  </p>
                </div>
                <span className="text-xs font-semibold text-slate-500 bg-slate-100 px-2.5 py-1 rounded-lg">
                  7 ngày
                </span>
              </div>

              <div className="h-40 md:h-44 flex items-end justify-between gap-2 md:gap-3 pt-4 px-1">
                {(data?.weeklyUsage || []).map((item, idx) => {
                  const heightPercent = Math.round(
                    (item.minutes / maxWeeklyMinutes) * 100
                  );
                  const isWeekend = item.day === 'T7' || item.day === 'CN';
                  return (
                    <div
                      key={idx}
                      className="flex-1 flex flex-col items-center gap-1.5"
                    >
                      <span className="text-[10px] md:text-[11px] font-semibold text-slate-500">
                        {item.minutes}p
                      </span>
                      <div className="w-full max-w-[36px] h-24 md:h-28 bg-slate-100 rounded-xl flex items-end overflow-hidden p-0.5">
                        <div
                          className={`w-full rounded-lg transition-all duration-300 ${
                            isWeekend ? 'bg-amber-400' : 'bg-blue-600'
                          }`}
                          style={{ height: `${heightPercent}%` }}
                        />
                      </div>
                      <span className="text-xs font-bold text-slate-600">
                        {item.day}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>

            <div className={`lg:col-span-5 bg-white rounded-2xl p-5 md:p-6 border border-slate-200 shadow-2xs space-y-3`}>
              <h3 className="font-bold text-sm text-slate-800 uppercase tracking-wider mb-3">
                Khung giờ được phép hôm nay
              </h3>
              {(data?.allowedSchedules || []).map((sched) => (
                <div
                  key={sched.id}
                  className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80 flex items-center justify-between gap-3"
                >
                  <div className="flex items-center gap-3">
                    <div
                      className={`w-9 h-9 rounded-xl flex items-center justify-center font-bold text-xs shrink-0 ${
                        sched.category === 'STUDY'
                          ? 'bg-emerald-50 text-emerald-600'
                          : sched.category === 'ENTERTAINMENT'
                          ? 'bg-amber-50 text-amber-600'
                          : 'bg-purple-50 text-purple-600'
                      }`}
                    >
                      {sched.category === 'STUDY' ? (
                        <BookOpen className="w-4 h-4" />
                      ) : sched.category === 'ENTERTAINMENT' ? (
                        <Clock className="w-4 h-4" />
                      ) : (
                        <Laptop className="w-4 h-4" />
                      )}
                    </div>
                    <div>
                      <div className="font-bold text-sm text-slate-800">
                        {sched.title}
                      </div>
                      <div className="text-xs text-slate-400">{sched.timeRange}</div>
                    </div>
                  </div>
                  <span
                    className={`text-[11px] font-bold px-2.5 py-1 rounded-full shrink-0 ${
                      sched.status === 'Đang mở'
                        ? 'bg-emerald-50 text-emerald-700'
                        : sched.status === 'Sắp hết'
                        ? 'bg-amber-50 text-amber-700'
                        : 'bg-slate-200 text-slate-600'
                    }`}
                  >
                    {sched.status}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </>
  );
}
