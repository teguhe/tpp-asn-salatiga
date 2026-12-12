import type { ReactNode } from 'react';

import { cn } from '@/lib/utils';

export type BadgeVariant = 'neutral' | 'success' | 'warning' | 'danger' | 'info' | 'accent';

const VARIANT_STYLES: Record<BadgeVariant, string> = {
  neutral: 'border-rule bg-surface-alt text-content-secondary',
  success: 'border-transparent bg-success-bg text-success',
  warning: 'border-transparent bg-warning-bg text-warning',
  danger: 'border-transparent bg-danger-bg text-danger',
  info: 'border-transparent bg-info-bg text-info',
  accent: 'border-transparent bg-accent-subtle text-accent',
};

interface BadgeProps {
  children: ReactNode;
  variant?: BadgeVariant;
  /** Ikon opsional di kiri label. */
  icon?: ReactNode;
  /** Titik indikator di kiri label. */
  dot?: boolean;
  className?: string;
  title?: string;
}

/**
 * Badge status ringkas (design.md §3): font 11px, bobot 600,
 * radius `3px`, tracking `0.02em`.
 */
export function Badge({
  children,
  variant = 'neutral',
  icon,
  dot = false,
  className,
  title,
}: BadgeProps) {
  return (
    <span
      title={title}
      className={cn(
        'inline-flex items-center gap-1 whitespace-nowrap rounded-badge border px-1.5 py-0.5 text-badge',
        VARIANT_STYLES[variant],
        className,
      )}
    >
      {dot ? <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden="true" /> : null}
      {icon}
      {children}
    </span>
  );
}
