import type { ReactNode } from 'react';

import { cn } from '@/lib/utils';

interface LedgerPanelProps {
  /** Judul panel (H2, 13.5px). */
  title: string;
  /** Subjudul/deskripsi opsional. */
  description?: string;
  /** Kontrol kecil di kanan header (badge, tombol). */
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  bodyClassName?: string;
}

/**
 * Panel dasar bergaya Impeccable ledger (design.md §6.1).
 * Header setinggi `36px` dengan latar `--bg-surface-alt` dan garis
 * bawah presisi; tanpa drop-shadow berlapis.
 */
export function LedgerPanel({
  title,
  description,
  actions,
  children,
  className,
  bodyClassName,
}: LedgerPanelProps) {
  return (
    <section className={cn('overflow-hidden rounded-md border border-rule bg-surface', className)}>
      <header className="flex h-9 items-center justify-between gap-2 border-b border-rule bg-surface-alt px-2.5">
        <div className="flex min-w-0 items-baseline gap-2">
          <h2 className="truncate text-panel-title text-content-primary">{title}</h2>
          {description ? (
            <p className="truncate text-[11px] text-content-muted">{description}</p>
          ) : null}
        </div>

        {actions ? <div className="flex shrink-0 items-center gap-1.5">{actions}</div> : null}
      </header>

      <div className={cn('min-w-0', bodyClassName)}>{children}</div>
    </section>
  );
}
