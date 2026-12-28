// File: src/components/policies/AppBudgetCard.jsx
// F1: ngân sách thời gian riêng cho từng nhóm ứng dụng (đếm độc lập với hạn mức giải trí chung).
import { useState } from 'react';

const GROUPS = [
  { key: 'GAMES', label: 'Trò chơi' },
  { key: 'ENTERTAINMENT', label: 'Giải trí' },
  { key: 'STUDY', label: 'Học tập' },
];

export default function AppBudgetCard({ rawPolicy, onPatchPolicy }) {
  const saved = rawPolicy?.app_budgets || {};
  const current = Object.fromEntries(GROUPS.map(({ key }) => [key, saved[key] == null ? '' : String(saved[key])]));
  const [draft, setDraft] = useState(null);
  const values = draft || current;
  const dirty = Boolean(draft) && GROUPS.some(({ key }) => draft[key] !== current[key]);
  const invalid = GROUPS.some(({ key }) => {
    const v = Number(values[key]);
    return values[key] !== '' && (!Number.isInteger(v) || v < 0 || v > 1440);
  });

  const save = (e) => {
    e.preventDefault();
    if (!dirty || invalid) return;
    const budgets = { ...saved };
    GROUPS.forEach(({ key }) => {
      budgets[key] = values[key] === '' ? null : Number(values[key]);
    });
    onPatchPolicy?.({ app_budgets: budgets });
    setDraft(null);
  };

  return (
    <form onSubmit={save} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
      <div>
        <h4 className="text-sm font-semibold text-slate-700">Ngân sách theo nhóm ứng dụng</h4>
        <p className="text-xs text-slate-500">Số phút mỗi ngày cho từng nhóm. Để trống là không giới hạn riêng.</p>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        {GROUPS.map(({ key, label }) => (
          <label key={key} className="text-xs font-semibold text-slate-600">
            {label} (phút)
            <input
              type="number"
              min="0"
              max="1440"
              step="1"
              value={values[key]}
              placeholder="Không giới hạn"
              onChange={(e) => setDraft({ ...values, [key]: e.target.value })}
              className="mt-1 w-full px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white text-sm font-bold text-slate-800"
            />
          </label>
        ))}
      </div>
      {invalid && <p className="text-xs font-semibold text-slate-900">Số phút phải từ 0 đến 1440.</p>}
      <button
        type="submit"
        disabled={!dirty || invalid}
        className="text-xs font-semibold px-3 py-1.5 rounded-lg bg-blue-600 text-white cursor-pointer disabled:opacity-40 disabled:cursor-default"
      >
        Lưu ngân sách
      </button>
    </form>
  );
}
