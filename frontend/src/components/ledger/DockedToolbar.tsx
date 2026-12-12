import type { ButtonHTMLAttributes, ReactNode } from 'react';

import { Search, type LucideIcon } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { cn } from '@/lib/utils';

export type DockedToolbarButtonVariant = 'default' | 'primary' | 'danger' | 'ghost';

const BUTTON_VARIANTS: Record<DockedToolbarButtonVariant, string> = {
  default: 'btn',
  primary: 'btn btn-primary',
  danger: 'btn btn-danger',
  ghost: 'btn btn-ghost',
};

interface DockedToolbarButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  icon?: LucideIcon;
  variant?: DockedToolbarButtonVariant;
  children?: ReactNode;
}

/**
 * Tombol compact tinggi `30px` untuk DockedToolbar (design.md §6.2).
 */
export function DockedToolbarButton({
  icon: Icon,
  variant = 'default',
  children,
  className,
  type = 'button',
  ...props
}: DockedToolbarButtonProps) {
  return (
    <button type={type} className={cn(BUTTON_VARIANTS[variant], className)} {...props}>
      {Icon ? <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" /> : null}
      {children}
    </button>
  );
}

export interface DockedToolbarProps {
  /** Aksi utama (tombol) di kiri. */
  children?: ReactNode;
  /** Pencarian cepat di kanan. */
  search?: {
    value: string;
    onChange: (value: string) => void;
    placeholder?: string;
  };
  /** Konten tambahan di kanan (filter, badge). */
  trailing?: ReactNode;
  className?: string;
}

/**
 * Strip aksi tepat di atas tabel (design.md §6.2).
 * Tombol dipisahkan vertical divider `1px`, pencarian cepat di kanan.
 */
export function DockedToolbar({ children, search, trailing, className }: DockedToolbarProps) {
  const { t } = useTranslation();

  return (
    <div
      className={cn(
        'toolbar flex min-h-[42px] flex-wrap items-center gap-1.5 border-b border-rule bg-surface-alt px-2 py-1.5',
        className,
      )}
    >
      {children}

      {search || trailing ? (
        <div className="ml-auto flex items-center gap-1.5">
          {search ? (
            <div className="relative">
              <Search
                className="pointer-events-none absolute left-1.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-content-muted"
                aria-hidden="true"
              />
              <input
                type="search"
                value={search.value}
                onChange={(event) => search.onChange(event.target.value)}
                placeholder={search.placeholder ?? t('common.search')}
                className="input h-[30px] w-[220px] pl-7 text-[12px]"
                aria-label={search.placeholder ?? t('common.search')}
              />
            </div>
          ) : null}

          {trailing}
        </div>
      ) : null}
    </div>
  );
}

/**
 * Pemisah vertikal `1px` antar kelompok tombol toolbar.
 */
export function DockedToolbarDivider() {
  return <span className="toolbar-divider" aria-hidden="true" />;
}
