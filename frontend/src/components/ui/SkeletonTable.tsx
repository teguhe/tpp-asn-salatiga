import { cn } from '@/lib/utils';

interface SkeletonTableProps {
  /** Jumlah baris skeleton yang dirender. */
  rows?: number;
  /** Jumlah kolom skeleton. */
  columns?: number;
  className?: string;
}

/**
 * Placeholder baris tabel saat data sedang dimuat (design.md §6.5).
 * Tinggi baris mengikuti token `--grid-row-height` agar layout tidak
 * melompat saat data selesai dimuat.
 */
export function SkeletonTable({ rows = 8, columns = 6, className }: SkeletonTableProps) {
  return (
    <div className={cn('overflow-hidden rounded-md border border-rule bg-surface', className)}>
      {/* Header */}
      <div className="flex h-row-header items-center gap-2 border-b border-rule bg-surface-alt px-2">
        {Array.from({ length: columns }).map((_, columnIndex) => (
          <div
            key={`header-${String(columnIndex)}`}
            className="skeleton h-2.5 flex-1"
            style={{ maxWidth: `${100 / columns}%` }}
          />
        ))}
      </div>

      {/* Rows */}
      {Array.from({ length: rows }).map((_, rowIndex) => (
        <div
          key={`row-${String(rowIndex)}`}
          className={cn(
            'flex h-row items-center gap-2 border-b border-rule px-2 last:border-b-0',
            rowIndex % 2 === 1 ? 'bg-surface-alt/40' : 'bg-surface',
          )}
        >
          {Array.from({ length: columns }).map((__, columnIndex) => (
            <div
              key={`cell-${String(rowIndex)}-${String(columnIndex)}`}
              className="skeleton h-2.5"
              style={{
                flex: columnIndex === 0 ? '0 0 24px' : 1,
                opacity: 1 - (columnIndex % 3) * 0.18,
              }}
            />
          ))}
        </div>
      ))}
    </div>
  );
}
