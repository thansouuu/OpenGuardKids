// File: src/pages/RequestsPage.jsx
// Yêu cầu từ con
import { Clock, CheckCircle2, XCircle, Globe, Edit3 } from 'lucide-react';

export default function RequestsPage({ data, replyInputs, setReplyInputs, editingReplyReqId, setEditingReplyReqId, editingReplyText, setEditingReplyText, triggerApproveWithReason, triggerRejectWithReason, handleSaveEditedReply }) {
  return (
        <div className="bg-white rounded-2xl p-5 md:p-6 border border-slate-200 shadow-2xs space-y-5">
          <div>
            <h2 className="text-lg md:text-xl font-bold text-slate-900">Yêu cầu từ con</h2>
            <p className="text-xs text-slate-500 mt-1">
              Con có thể xin thêm giờ hoặc xin mở một trang web kèm lý do. Bạn có thể ghi lại lời nhắn / lý do trước khi bấm Duyệt hoặc Từ chối (hoặc sửa lại lý do bất kỳ lúc nào).
            </p>
          </div>

          <div className="space-y-3">
            {(data?.requestsHistory || []).map((req) => (
              <div
                key={req.id}
                className="p-4 rounded-xl bg-slate-50 border border-slate-200/80 space-y-3"
              >
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                  <div className="flex items-start gap-3.5">
                    <div
                      className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 ${
                        req.type === 'TIME_EXTENSION'
                          ? 'bg-amber-100 text-amber-700'
                          : 'bg-purple-100 text-purple-700'
                      }`}
                    >
                      {req.type === 'TIME_EXTENSION' ? (
                        <Clock className="w-5 h-5" />
                      ) : (
                        <Globe className="w-5 h-5" />
                      )}
                    </div>
                    <div>
                      <div className="font-bold text-sm text-slate-900">
                        {req.title}
                      </div>
                      <div className="text-sm text-slate-600 italic mt-0.5">
                        "{req.reason}"
                      </div>
                      <div className="text-xs text-slate-400 mt-1">
                        {data?.child?.name} • {req.createdAt}
                      </div>
                      {req.parentReply && (
                        <div className="mt-1.5 flex flex-wrap items-center gap-2">
                          <div className="text-xs text-teal-700 bg-teal-50 border border-teal-200 px-2.5 py-1 rounded-lg">
                            💬 Lý do phản hồi của Bố/Mẹ: <strong>"{req.parentReply}"</strong>
                          </div>
                          <button
                            type="button"
                            onClick={() => {
                              setEditingReplyReqId(req.id);
                              setEditingReplyText(req.parentReply);
                            }}
                            className="text-[11px] font-bold text-blue-600 hover:underline flex items-center gap-1 cursor-pointer"
                          >
                            <Edit3 className="w-3 h-3" /> Sửa lý do
                          </button>
                        </div>
                      )}
                    </div>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    {req.status === 'APPROVED' && (
                      <span className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-50 text-emerald-700 text-xs font-bold border border-emerald-200">
                        <CheckCircle2 className="w-3.5 h-3.5" /> Đã duyệt
                      </span>
                    )}
                    {req.status === 'REJECTED' && (
                      <span className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-rose-50 text-rose-700 text-xs font-bold border border-rose-200">
                        <XCircle className="w-3.5 h-3.5" /> Đã từ chối
                      </span>
                    )}
                  </div>
                </div>

                {/* Form sửa lại lý do phản hồi cho yêu cầu đã duyệt/từ chối */}
                {editingReplyReqId === req.id && (
                  <form
                    onSubmit={(e) => handleSaveEditedReply(e, req.id)}
                    className="pt-2 border-t border-slate-200/70 flex flex-wrap gap-2"
                  >
                    <input
                      type="text"
                      value={editingReplyText}
                      onChange={(e) => setEditingReplyText(e.target.value)}
                      placeholder="Nhập lý do phản hồi mới..."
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
                      onClick={() => setEditingReplyReqId(null)}
                      className="px-3 py-1.5 rounded-lg bg-slate-200 text-slate-700 text-xs font-semibold cursor-pointer"
                    >
                      Hủy
                    </button>
                  </form>
                )}

                {/* Nếu đang chờ duyệt: Hiển thị ô nhập lý do phản hồi cho Phụ huynh */}
                {req.status === 'PENDING' && (
                  <div className="pt-3 border-t border-slate-200/70 flex flex-col sm:flex-row gap-2">
                    <input
                      type="text"
                      value={replyInputs[req.id] || ''}
                      onChange={(e) =>
                        setReplyInputs((prev) => ({ ...prev, [req.id]: e.target.value }))
                      }
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') {
                          e.preventDefault();
                          triggerApproveWithReason(req.id);
                        }
                      }}
                      placeholder="Nhập lý do đồng ý hoặc từ chối để con hiểu (VD: Mẹ mở cho con 30p làm bài nhé)..."
                      className="flex-1 px-3.5 py-2 rounded-xl border border-slate-200 bg-white text-xs"
                    />
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => triggerApproveWithReason(req.id)}
                        className="flex-1 sm:flex-initial px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold cursor-pointer"
                      >
                        Duyệt
                      </button>
                      <button
                        type="button"
                        onClick={() => triggerRejectWithReason(req.id)}
                        className="flex-1 sm:flex-initial px-4 py-2 rounded-xl bg-white border border-slate-200 hover:bg-slate-100 text-slate-700 text-xs font-bold cursor-pointer"
                      >
                        Từ chối
                      </button>
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
  );
}
