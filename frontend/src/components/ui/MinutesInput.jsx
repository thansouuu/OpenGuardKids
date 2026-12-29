// File: src/components/ui/MinutesInput.jsx
// Ô nhập số phút: cho xóa trắng và gõ tự do, chỉ lưu khi nhấn Enter hoặc rời khỏi ô.
import { useState } from 'react';

export default function MinutesInput({ value, min = 1, max = 1440, onCommit, ...rest }) {
  const [draft, setDraft] = useState(null);

  const commit = () => {
    if (draft === null) return;
    const minutes = Number(draft);
    setDraft(null); // giá trị không hợp lệ thì ô trở về số đang lưu
    if (draft.trim() !== '' && Number.isInteger(minutes) && minutes >= min && minutes <= max && minutes !== value) {
      onCommit(minutes);
    }
  };

  return (
    <input
      type="number"
      min={min}
      max={max}
      step="1"
      value={draft ?? value ?? ''}
      onChange={(e) => setDraft(e.target.value)}
      onBlur={commit}
      onKeyDown={(e) => {
        if (e.key === 'Enter') {
          e.preventDefault();
          commit();
        }
        if (e.key === 'Escape') setDraft(null);
      }}
      {...rest}
    />
  );
}
