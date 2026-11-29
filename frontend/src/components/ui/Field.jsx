// File: src/components/ui/Field.jsx
// Ô nhập kiểu Vertigo: nhãn đọc cho trình đọc màn hình và hiện làm placeholder; lỗi/gợi ý nằm ngay bên dưới.
import { useId } from 'react';
import { captionClass, errorClass, inputClass } from './vertigo';

export default function Field({ label, error, hint, className = '', inputClassName = '', ...rest }) {
  const id = useId();
  const noteId = `${id}-note`;
  return (
    <div className={`flex flex-col gap-1.5 ${className}`}>
      <label htmlFor={id} className="sr-only">
        {label}
      </label>
      <input
        id={id}
        placeholder={label}
        aria-invalid={error ? true : undefined}
        aria-describedby={error || hint ? noteId : undefined}
        className={`${inputClass} ${inputClassName}`}
        {...rest}
      />
      {error ? (
        <p id={noteId} className={errorClass}>
          {error}
        </p>
      ) : hint ? (
        <p id={noteId} className={captionClass}>
          {hint}
        </p>
      ) : null}
    </div>
  );
}
