import type { ButtonHTMLAttributes, ReactNode } from 'react';

type Variant = 'sky' | 'amber' | 'emerald' | 'ghost';

interface GlowButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  children: ReactNode;
  fullWidth?: boolean;
}

const variantClass: Record<Variant, string> = {
  sky: 'glow-btn-sky font-semibold',
  amber: 'glow-btn-amber font-semibold',
  emerald: 'glow-btn-emerald font-semibold',
  ghost: 'glow-btn-ghost font-medium',
};

export function GlowButton({
  variant = 'sky',
  children,
  fullWidth,
  className = '',
  disabled,
  ...props
}: GlowButtonProps) {
  return (
    <button
      type="button"
      disabled={disabled}
      className={[
        'glow-btn inline-flex items-center justify-center gap-2 rounded-2xl px-6 py-3.5 text-sm',
        'disabled:cursor-not-allowed disabled:opacity-40 disabled:transform-none disabled:shadow-none',
        fullWidth ? 'w-full' : '',
        variantClass[variant],
        className,
      ]
        .filter(Boolean)
        .join(' ')}
      {...props}
    >
      {children}
    </button>
  );
}
