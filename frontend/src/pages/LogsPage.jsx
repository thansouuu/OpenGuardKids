// File: src/pages/LogsPage.jsx
// Nhật ký thay đổi luật (F4, NT5)
import { History } from 'lucide-react';

export default function LogsPage({ data }) {
  return (
        <div className="bg-white rounded-2xl p-5 md:p-6 border border-slate-200 shadow-2xs space-y-4">
          <div>
            <h2 className="text-lg md:text-xl font-bold text-slate-900">
              Nhật ký thay đổi chính sách
            </h2>
            <p className="text-xs text-slate-500 mt-1">
              Mọi thay đổi về khung giờ, danh mục lọc web và lý do chặn/mở đều được hiển thị minh bạch cho cả phụ huynh và trẻ cùng xem.
            </p>
          </div>
          <div className="space-y-2.5">
            {(data?.policyChangeLogs || []).map((log) => (
              <div
                key={log.id}
                className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
              >
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 rounded-lg bg-blue-50 text-blue-700 flex items-center justify-center shrink-0">
                    <History className="w-4 h-4" />
                  </div>
                  <div>
                    <div className="font-semibold text-sm text-slate-800">
                      {log.action}
                    </div>
                    <div className="text-xs text-slate-400">
                      Thực hiện bởi: {log.actor} • IP: <span className="font-mono">{log.ip}</span>
                    </div>
                    {log.changes?.length > 0 && (
                      <ul className="mt-1.5 space-y-0.5 text-xs text-slate-600">
                        {log.changes.map((change) => (
                          <li key={change.label}>
                            <span className="font-semibold">{change.label}:</span>{' '}
                            {change.from && (
                              <>
                                <span className="text-slate-400 line-through break-all">{change.from}</span>
                                {' → '}
                              </>
                            )}
                            <span className="break-all">{change.to}</span>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>
                <span className="text-xs font-mono text-slate-400 pl-11 sm:pl-0">{log.time}</span>
              </div>
            ))}
          </div>
        </div>
  );
}
