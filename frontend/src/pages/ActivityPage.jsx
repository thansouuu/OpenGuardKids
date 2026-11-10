// File: src/pages/ActivityPage.jsx
// Báo cáo hoạt động (F3)
import { Doughnut, Bar } from '../components/charts/LazyCharts';
import { HourlyUsageCard, ReportToolbar, SuggestionsCard } from '../components/advanced/AdvancedFeatures';

export default function ActivityPage({ data, onWipeChildData, wipeConfirming, setWipeConfirming, donutChartData, barChartData, childId, onNotify, onPatchPolicy, rawWeekSummary }) {
  return (
        <div className="space-y-5">
          <div className="bg-white rounded-2xl p-5 md:p-6 border border-slate-200 shadow-2xs">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <h2 className="text-lg md:text-xl font-bold text-slate-900">
                Báo cáo Hoạt động & Biểu đồ Tổng quan
              </h2>
              <ReportToolbar childId={childId} onNotify={onNotify} />
            </div>
            <p className="text-xs text-slate-500 mt-1">
              Chỉ thống kê tên ứng dụng, tên miền và thời lượng sử dụng; tôn trọng quyền riêng tư của con.
            </p>

            <div className={`grid grid-cols-1 md:grid-cols-2 gap-6 mt-6 items-center`}>
              <div className="max-w-[220px] mx-auto">
                <Doughnut data={donutChartData} />
              </div>
              <div>
                <Bar
                  data={barChartData}
                  options={{
                    responsive: true,
                    plugins: { legend: { display: false } },
                  }}
                />
              </div>
            </div>
          </div>

          <SuggestionsCard childId={childId} onPatchPolicy={onPatchPolicy} onNotify={onNotify} />
          <HourlyUsageCard weekSummary={rawWeekSummary} />

          {/* F3: số lần bị chặn, top 10 ứng dụng, top 10 tên miền (chỉ tên .exe và tên miền cấp hai - NT2) */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            {[
              { label: 'Lần bị chặn hôm nay', value: data?.blockedSummary?.total ?? 0 },
              { label: 'Tên miền bị chặn', value: data?.blockedSummary?.domains ?? 0 },
              { label: 'Ứng dụng bị chặn', value: data?.blockedSummary?.apps ?? 0 },
            ].map((stat) => (
              <div key={stat.label} className="bg-white rounded-2xl p-4 border border-slate-200 shadow-2xs">
                <div className="text-xs text-slate-500">{stat.label}</div>
                <div className="text-2xl font-bold text-slate-900 tabular mt-1">{stat.value}</div>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-2xs">
              <h3 className="font-bold text-sm text-slate-900 mb-3">Top 10 ứng dụng hôm nay</h3>
              {(data?.appUsageTop || []).length === 0 ? (
                <p className="text-xs text-slate-400">Chưa có dữ liệu ứng dụng hôm nay.</p>
              ) : (
                <ol className="space-y-2">
                  {data.appUsageTop.map((app) => (
                    <li key={app.name} className="flex items-center justify-between gap-3 text-sm">
                      <span className="font-mono text-xs text-slate-700 truncate">{app.name}</span>
                      <span className="text-xs font-semibold text-slate-500 tabular shrink-0">{app.minutes} phút</span>
                    </li>
                  ))}
                </ol>
              )}
            </div>
            <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-2xs">
              <h3 className="font-bold text-sm text-slate-900 mb-3">Top 10 tên miền hôm nay</h3>
              {(data?.topDomains || []).length === 0 ? (
                <p className="text-xs text-slate-400">Chưa có dữ liệu tên miền hôm nay.</p>
              ) : (
                <ol className="space-y-2">
                  {data.topDomains.map((item) => (
                    <li key={item.domain} className="flex items-center justify-between gap-3 text-sm">
                      <span className="font-mono text-xs text-slate-700 truncate">{item.domain}</span>
                      <span className="text-xs font-semibold text-slate-500 tabular shrink-0">{item.queries} lượt</span>
                    </li>
                  ))}
                </ol>
              )}
            </div>
          </div>

          <div className="bg-white rounded-2xl p-5 md:p-6 border border-slate-200 shadow-2xs">
            <h3 className="font-bold text-base text-slate-900 mb-4">
              Lịch sử Lọc mạng DNS (Kèm lý do Chặn / Cho phép)
            </h3>

            {/* Giao diện Thẻ DNS trên Điện thoại */}
            <div className={`block md:hidden space-y-3`}>
              {(data?.dnsRecentEvents || []).map((item, idx) => (
                <div
                  key={`${item.domain}-${idx}`}
                  className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80 space-y-2"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-sm text-slate-900">{item.domain}</span>
                    {item.action === 'BLOCKED' && (
                      <span className="px-2.5 py-0.5 rounded-md text-xs font-bold bg-slate-100 text-slate-900 border border-slate-200">
                        Đã chặn
                      </span>
                    )}
                    {item.action === 'SAFESEARCH' && (
                      <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-amber-50 text-amber-700 border border-amber-200">
                        SafeSearch
                      </span>
                    )}
                    {item.action === 'ALLOWED' && (
                      <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                        Cho phép
                      </span>
                    )}
                  </div>
                  <div className="text-xs text-slate-600">
                    <strong>Lý do:</strong> {item.reason}
                  </div>
                  <div className="flex items-center justify-between text-xs text-slate-400 pt-1 border-t border-slate-200/60">
                    <span>Bởi: {item.ruleBy || data?.parent?.name}</span>
                    <span className="font-mono">{item.time}</span>
                  </div>
                </div>
              ))}
            </div>

            {/* Giao diện Bảng DNS trên Máy tính */}
              <div className="hidden md:block overflow-x-auto">
                <table className="w-full text-left border-collapse text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 text-xs text-slate-400 uppercase bg-slate-50">
                      <th className="py-3 px-4 rounded-tl-lg">Thời gian</th>
                      <th className="py-3 px-4">Tên miền</th>
                      <th className="py-3 px-4">Lý do Chặn / Cho phép</th>
                      <th className="py-3 px-4">Người đặt luật</th>
                      <th className="py-3 px-4 rounded-tr-lg">Hành vi</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(data?.dnsRecentEvents || []).map((item, idx) => (
                      <tr key={`${item.domain}-${idx}`} className="hover:bg-slate-50">
                        <td className="py-3 px-4 font-mono text-xs text-slate-500">
                          {item.time}
                        </td>
                        <td className="py-3 px-4 font-semibold text-slate-800">
                          {item.domain}
                        </td>
                        <td className="py-3 px-4 text-slate-600">{item.reason}</td>
                        <td className="py-3 px-4 text-xs text-slate-500">
                          {item.ruleBy || data?.parent?.name}
                        </td>
                        <td className="py-3 px-4">
                          {item.action === 'BLOCKED' && (
                            <span className="px-2.5 py-1 rounded-md text-xs font-bold bg-slate-100 text-slate-900 border border-slate-200">
                              Đã chặn
                            </span>
                          )}
                          {item.action === 'SAFESEARCH' && (
                            <span className="px-2.5 py-1 rounded-full text-xs font-bold bg-amber-50 text-amber-700 border border-amber-200">
                              SafeSearch
                            </span>
                          )}
                          {item.action === 'ALLOWED' && (
                            <span className="px-2.5 py-1 rounded-full text-xs font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                              Cho phép
                            </span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
          </div>

          {/* F3: Xóa toàn bộ dữ liệu của con, xác nhận 2 bước */}
          <div className="bg-white rounded-2xl p-5 md:p-6 border border-rose-200 shadow-2xs space-y-3">
            <div>
              <h3 className="font-bold text-sm text-slate-900">Xóa toàn bộ dữ liệu của con tôi</h3>
              <p className="text-xs text-slate-500 mt-1">
                Dữ liệu hoạt động tự xóa sau 90 ngày. Bạn có thể xóa sớm hơn bất cứ lúc nào; máy của con cũng nhận
                lệnh xóa bộ đệm cục bộ. Chính sách và thiết bị đã ghép đôi được giữ nguyên.
              </p>
            </div>
            {wipeConfirming ? (
              <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 space-y-2.5">
                <p className="text-xs font-semibold text-rose-800">
                  Bạn chắc chắn chứ? Toàn bộ sự kiện và yêu cầu của {data?.child?.name} sẽ bị xóa và không khôi phục được.
                </p>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={async () => {
                      await onWipeChildData();
                      setWipeConfirming(false);
                    }}
                    className="h-9 px-3.5 rounded-lg bg-rose-600/10 hover:bg-rose-600/20 text-rose-600 font-medium text-sm cursor-pointer active:scale-[0.97] transition-[background-color,scale]"
                  >
                    Xác nhận xóa
                  </button>
                  <button
                    type="button"
                    onClick={() => setWipeConfirming(false)}
                    className="px-3.5 py-2 rounded-xl bg-white border border-slate-200 text-slate-600 text-xs font-semibold cursor-pointer"
                  >
                    Hủy
                  </button>
                </div>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => setWipeConfirming(true)}
                className="px-3.5 py-2 rounded-xl bg-rose-50 hover:bg-rose-100 border border-rose-200 text-rose-700 text-xs font-bold cursor-pointer"
              >
                Xóa toàn bộ dữ liệu của con tôi
              </button>
            )}
          </div>
        </div>
  );
}
