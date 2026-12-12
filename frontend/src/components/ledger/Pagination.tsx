import { useMemo } from 'react';

import { ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { cn } from '@/lib/utils';

const DEFAULT_PAGE_SIZE_OPTIONS = [10, 25, 50, 100];

interface PaginationProps {
  pageIndex: number;
  pageSize: number;
  pageCount: number;
  totalRows: number;
  pageSizeOptions?: number[];
  onPageIndexChange: (index: number) => void;
  onPageSizeChange: (size: number) => void;
  className?: string;
}

type PageToken = number | 'ellipsis';

function buildPageTokens(pageIndex: number, pageCount: number): PageToken[] {
  if (pageCount <= 0) {
    return [];
  }

  if (pageCount <= 7) {
    return Array.from({ length: pageCount }, (_, index) => index);
  }

  const tokens: PageToken[] = [0];
  const start = Math.max(1, pageIndex - 1);
  const end = Math.min(pageCount - 2, pageIndex + 1);

  if (start > 1) {
    tokens.push('ellipsis');
  }

  for (let page = start; page <= end; page += 1) {
    tokens.push(page);
  }

  if (end < pageCount - 2) {
    tokens.push('ellipsis');
  }

  tokens.push(pageCount - 1);

  return tokens;
}

/**
 * Kontrol pagination wajib untuk seluruh tabel data (prd.md §4.7).
 * Template: 10 / 25 / 50 / 100 baris per halaman, navigasi lengkap.
 */
export function Pagination({
  pageIndex,
  pageSize,
  pageCount,
  totalRows,
  pageSizeOptions = DEFAULT_PAGE_SIZE_OPTIONS,
  onPageIndexChange,
  onPageSizeChange,
  className,
}: PaginationProps) {
  const { t } = useTranslation();

  const tokens = useMemo(() => buildPageTokens(pageIndex, pageCount), [pageIndex, pageCount]);

  const from = totalRows === 0 ? 0 : pageIndex * pageSize + 1;
  const to = Math.min(totalRows, (pageIndex + 1) * pageSize);
  const isFirst = pageIndex <= 0;
  const isLast = pageIndex >= pageCount - 1;

  return (
    <div
      className={cn(
        'pagination flex flex-wrap items-center justify-between gap-2 border-t border-rule bg-surface px-2 py-1.5',
        className,
      )}
      role="navigation"
      aria-label="Pagination"
    >
      <p className="text-[11px] text-content-muted">
        {t('grid.showing', { from, to, total: totalRows })}
      </p>

      <div className="flex items-center gap-1">
        <label className="mr-1 flex items-center gap-1 text-[11px] text-content-muted">
          <span className="sr-only">{t('grid.rowsPerPage')}</span>
          <select
            value={pageSize}
            onChange={(event) => onPageSizeChange(Number(event.target.value))}
            className="input h-6 w-[58px] cursor-pointer px-1 text-[11px]"
            aria-label={t('grid.rowsPerPage')}
          >
            {pageSizeOptions.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
        </label>

        <button
          type="button"
          className="btn-icon h-6 w-6"
          onClick={() => onPageIndexChange(0)}
          disabled={isFirst}
          aria-label="Halaman pertama"
        >
          <ChevronsLeft className="h-3.5 w-3.5" aria-hidden="true" />
        </button>

        <button
          type="button"
          className="btn-icon h-6 w-6"
          onClick={() => onPageIndexChange(Math.max(0, pageIndex - 1))}
          disabled={isFirst}
          aria-label={t('grid.prev')}
        >
          <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
        </button>

        {tokens.map((token, position) =>
          token === 'ellipsis' ? (
            <span
              key={`ellipsis-${String(position)}`}
              className="px-1 text-[11px] text-content-muted"
              aria-hidden="true"
            >
              …
            </span>
          ) : (
            <button
              key={`page-${String(token)}`}
              type="button"
              onClick={() => onPageIndexChange(token)}
              aria-current={token === pageIndex ? 'page' : undefined}
              className={cn(
                'h-6 min-w-6 rounded-sm border px-1.5 font-mono-num text-[11px] transition-colors duration-[120ms]',
                token === pageIndex
                  ? 'border-accent bg-accent font-semibold text-white'
                  : 'border-rule bg-surface text-content-secondary hover:bg-surface-alt',
              )}
            >
              {token + 1}
            </button>
          ),
        )}

        <button
          type="button"
          className="btn-icon h-6 w-6"
          onClick={() => onPageIndexChange(Math.min(pageCount - 1, pageIndex + 1))}
          disabled={isLast}
          aria-label={t('grid.next')}
        >
          <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
        </button>

        <button
          type="button"
          className="btn-icon h-6 w-6"
          onClick={() => onPageIndexChange(pageCount - 1)}
          disabled={isLast}
          aria-label="Halaman terakhir"
        >
          <ChevronsRight className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}
