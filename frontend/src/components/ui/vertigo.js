// File: src/components/ui/vertigo.js
// Công thức lớp CSS theo vertigo/DESIGN.md (nút, ô nhập, chữ) cho màn đăng nhập.

export const inputClass =
  'h-9 w-full min-w-0 rounded-[4px] border border-seam bg-transparent px-2.5 text-base text-ink outline-none ' +
  'transition-[border-color,box-shadow] placeholder:text-pencil focus-visible:border-vg-ring focus-visible:ring-3 ' +
  'focus-visible:ring-vg-ring/50 aria-invalid:border-vg-red aria-invalid:ring-3 aria-invalid:ring-vg-red/20 md:text-sm';

const variants = {
  primary: 'bg-ink-primary font-medium text-ink-primary-foreground hover:bg-ink-primary/80',
  pill: 'bg-fill/60 text-ink hover:bg-fill',
  ghost: 'text-pencil hover:bg-fill hover:text-ink',
};

const sizes = {
  sm: 'h-8 gap-1.5 px-2.5 text-sm',
  md: 'h-9 gap-2 px-3.5 text-sm',
};

export const buttonClass = (variant = 'pill', size = 'md') =>
  'inline-flex shrink-0 items-center justify-center whitespace-nowrap rounded-[4px] outline-none cursor-pointer ' +
  'transition-[background-color,color,scale] duration-150 select-none focus-visible:ring-3 focus-visible:ring-vg-ring/50 ' +
  'active:scale-[0.97] disabled:pointer-events-none disabled:opacity-50 [&_svg]:shrink-0 ' +
  `${variants[variant]} ${sizes[size]}`;

export const titleClass = 'font-sans text-lg font-semibold tracking-tight text-ink';
export const captionClass = 'text-xs text-pencil';
export const errorClass = 'text-xs text-vg-red';
export const labelClass = 'text-[11px] font-bold tracking-[0.14em] uppercase text-pencil';
