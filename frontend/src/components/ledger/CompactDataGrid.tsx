import { useState, type ReactNode } from 'react';

import {
  flexRender,
  getCoreRowModel,
  getPaginationRowModel,
  getSortedRowModel,
  useReactTable,
  type Cell,
  type ColumnDef,
  type SortingState,
} from '@tanstack/react-table';
import { ArrowDown, ArrowUp, ArrowUpDown } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { SkeletonTable } from '@/components/ui/SkeletonTable';
import { cn } from '@/lib/utils';
import { usePrintMode } from '@/lib/usePrintMode';

import { Pagination } from './Pagination';

const DEFAULT_PAGE_SIZE = 25;

/**
 * Render isi sel grid tanpa membuat komponen baru pada setiap render.
 *
 * `@tanstack/react-table` v8.20 memperlakukan **semua** fungsi `cell` sebagai
 * komponen (`isReactComponent` menganggap function = komponen), sehingga
 * `flexRender` memakai `React.createElement(fn)` dengan identitas fungsi yang
 * berubah setiap definisi kolom dibangun ulang. Akibatnya sel berisi input
 * (mis. `MoneyInput`/`CountInput`) di-unmount lalu mount ulang pada setiap
 * ketikan → fokus hilang dan hanya satu digit tersimpan.
 *
 * Fungsi ini memanggil renderer sel secara langsung (kecuali komponen kelas)
 * agar elemen hasilnya mempertahankan tipe stabil dan DOM input tidak diganti.
 */
function renderCellContent<TData>(cell: Cell<TData, unknown>): ReactNode {
  const renderer = cell.column.columnDef.cell;

  if (!renderer) {
    return null;
  }

  if (typeof renderer === 'function') {
    const prototype = (renderer as { prototype?: { isReactComponent?: boolean } }).prototype;

    if (prototype?.isReactComponent) {
      return flexRender(renderer, cell.getContext());
    }

    return (renderer as (context: unknown) => ReactNode)(cell.getContext());
  }

  return renderer;
}

function SortIndicator({ direction }: { direction: false | 'asc' | 'desc' }) {
  if (direction === 'asc') {
    return <ArrowUp className="h-3 w-3 shrink-0" aria-hidden="true" />;
  }

  if (direction === 'desc') {
    return <ArrowDown className="h-3 w-3 shrink-0" aria-hidden="true" />;
  }

  return <ArrowUpDown className="h-3 w-3 shrink-0 opacity-40" aria-hidden="true" />;
}

export interface CompactPaginationProps {
  pageIndex: number;
  pageSize: number;
  pageCount: number;
  totalRows: number;
  pageSizeOptions?: number[];
  onPageIndexChange: (index: number) => void;
  onPageSizeChange: (size: number) => void;
}

export interface CompactDataGridProps<TData> {
  /** Seluruh baris data (pagination ditangani internal). */
  data: TData[];
  columns: ColumnDef<TData>[];
  isLoading?: boolean;
  pageSizeOptions?: number[];
  initialPageSize?: number;
  /** Jumlah kolom paling kiri yang dibekukan (sticky). */
  frozenColumns?: number;
  /** Baris footer ringkasan (pinned). */
  footer?: ReactNode | ((rows: TData[]) => ReactNode);
  /** Tinggi maksimum area scroll (CSS length). */
  maxHeight?: string;
  emptyMessage?: string;
  className?: string;
  onRowClick?: (row: TData) => void;
  getRowClassName?: (row: TData) => string | undefined;
  getRowId?: (row: TData) => string;
  /**
   * Mode paginasi server-side: data diasumsikan sudah satu halaman.
   * Bila diisi, pagination internal dinonaktifkan.
   */
  manualPagination?: CompactPaginationProps;
}

/**
 * Grid data berdensitas tinggi (design.md §6.3).
 * - Baris `--grid-row-height` (28px, terkonfirmasi ultra-compact)
 * - Sticky header + frozen columns
 * - Zebra rows, border presisi `1px`
 * - Footer summary ter-pin
 * - Pagination wajib (10/25/50/100) & render penuh saat cetak
 */
export function CompactDataGrid<TData>({
  data,
  columns,
  isLoading = false,
  pageSizeOptions,
  initialPageSize = DEFAULT_PAGE_SIZE,
  frozenColumns = 0,
  footer,
  maxHeight = 'calc(100vh - 320px)',
  emptyMessage,
  className,
  onRowClick,
  getRowClassName,
  getRowId,
  manualPagination,
}: CompactDataGridProps<TData>) {
  const { t } = useTranslation();
  const isPrinting = usePrintMode();

  const [sorting, setSorting] = useState<SortingState>([]);
  const [pagination, setPagination] = useState({ pageIndex: 0, pageSize: initialPageSize });

  const table = useReactTable<TData>({
    data,
    columns,
    state: { sorting, pagination },
    onSortingChange: setSorting,
    onPaginationChange: setPagination,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
    getRowId: getRowId ? (originalRow) => getRowId(originalRow) : undefined,
    manualPagination: Boolean(manualPagination),
    pageCount: manualPagination?.pageCount,
    defaultColumn: { size: 160, minSize: 56 },
  });

  const visibleLeafColumns = table.getVisibleLeafColumns();
  const frozenOffsets = new Map<string, number>();

  let offsetAccumulator = 0;

  for (const column of visibleLeafColumns.slice(0, frozenColumns)) {
    frozenOffsets.set(column.id, offsetAccumulator);
    offsetAccumulator += column.getSize();
  }

  // Saat mencetak, render seluruh baris terfilter (prd.md §4.7).
  const rows = isPrinting
    ? table.getPrePaginationRowModel().rows
    : manualPagination
      ? table.getCoreRowModel().rows
      : table.getRowModel().rows;

  const allRows = (
    manualPagination ? table.getCoreRowModel() : table.getPrePaginationRowModel()
  ).rows.map((row) => row.original);

  const footerContent = typeof footer === 'function' ? footer(allRows) : footer;

  if (isLoading) {
    return (
      <div className={className}>
        <SkeletonTable rows={6} columns={Math.max(visibleLeafColumns.length, 4)} />
      </div>
    );
  }

  return (
    <div className={cn('flex min-w-0 flex-col', className)}>
      <div
        className="print-area scrollbar-thin relative overflow-auto print:max-h-none print:overflow-visible"
        style={isPrinting ? undefined : { maxHeight }}
      >
        <table className="print-table w-full border-collapse text-[12.5px]">
          <thead>
            {table.getHeaderGroups().map((headerGroup) => (
              <tr key={headerGroup.id} className="h-row-header">
                {headerGroup.headers.map((header) => {
                  const isFrozen = frozenOffsets.has(header.column.id);

                  return (
                    <th
                      key={header.id}
                      scope="col"
                      className={cn(
                        'sticky top-0 z-10 whitespace-nowrap border-b border-r border-rule bg-surface-alt px-2 text-left align-middle text-grid-header uppercase text-content-secondary last:border-r-0',
                        isFrozen && 'z-20',
                      )}
                      style={{
                        width: header.getSize(),
                        left: isFrozen ? frozenOffsets.get(header.column.id) : undefined,
                      }}
                    >
                      {header.isPlaceholder ? null : (
                        <div
                          className={cn(
                            'flex items-center gap-1',
                            header.column.getCanSort() && 'cursor-pointer select-none',
                          )}
                          onClick={header.column.getToggleSortingHandler()}
                          role={header.column.getCanSort() ? 'button' : undefined}
                          tabIndex={header.column.getCanSort() ? 0 : undefined}
                          onKeyDown={(event) => {
                            if (event.key === 'Enter' || event.key === ' ') {
                              event.preventDefault();
                              header.column.getToggleSortingHandler()?.(event);
                            }
                          }}
                        >
                          {flexRender(header.column.columnDef.header, header.getContext())}
                          {header.column.getCanSort() ? (
                            <SortIndicator direction={header.column.getIsSorted()} />
                          ) : null}
                        </div>
                      )}
                    </th>
                  );
                })}
              </tr>
            ))}
          </thead>

          <tbody>
            {rows.length === 0 ? (
              <tr>
                <td
                  colSpan={visibleLeafColumns.length}
                  className="h-20 px-2 text-center text-[12px] text-content-muted"
                >
                  {emptyMessage ?? t('grid.empty')}
                </td>
              </tr>
            ) : (
              rows.map((row) => (
                <tr
                  key={row.id}
                  onClick={onRowClick ? () => onRowClick(row.original) : undefined}
                  className={cn(
                    'h-row border-b border-rule transition-colors duration-[120ms] hover:bg-accent-subtle/50',
                    row.index % 2 === 1 ? 'bg-surface-alt/40' : 'bg-surface',
                    onRowClick && 'cursor-pointer',
                    getRowClassName?.(row.original),
                  )}
                >
                  {row.getVisibleCells().map((cell) => {
                    const isFrozen = frozenOffsets.has(cell.column.id);

                    return (
                      <td
                        key={cell.id}
                        className={cn(
                          'overflow-hidden text-ellipsis whitespace-nowrap border-r border-rule px-2 align-middle text-grid-cell text-content-primary last:border-r-0',
                          isFrozen && 'sticky z-[5] bg-inherit',
                        )}
                        style={{
                          width: cell.column.getSize(),
                          left: isFrozen ? frozenOffsets.get(cell.column.id) : undefined,
                          paddingTop: 'var(--grid-cell-padding-y)',
                          paddingBottom: 'var(--grid-cell-padding-y)',
                        }}
                      >
                        {renderCellContent(cell)}
                      </td>
                    );
                  })}
                </tr>
              ))
            )}
          </tbody>

          {footerContent ? (
            <tfoot>
              <tr className="sticky bottom-0 z-10 bg-surface-alt">
                <td
                  colSpan={visibleLeafColumns.length}
                  className="border-t-2 border-rule-strong px-2 py-1.5 text-[12px] font-bold text-content-primary"
                >
                  {footerContent}
                </td>
              </tr>
            </tfoot>
          ) : null}
        </table>
      </div>

      {isPrinting ? null : manualPagination ? (
        <Pagination
          pageIndex={manualPagination.pageIndex}
          pageSize={manualPagination.pageSize}
          pageCount={Math.max(manualPagination.pageCount, 1)}
          totalRows={manualPagination.totalRows}
          pageSizeOptions={manualPagination.pageSizeOptions ?? pageSizeOptions}
          onPageIndexChange={manualPagination.onPageIndexChange}
          onPageSizeChange={manualPagination.onPageSizeChange}
        />
      ) : (
        <Pagination
          pageIndex={table.getState().pagination.pageIndex}
          pageSize={table.getState().pagination.pageSize}
          pageCount={Math.max(table.getPageCount(), 1)}
          totalRows={table.getPrePaginationRowModel().rows.length}
          pageSizeOptions={pageSizeOptions}
          onPageIndexChange={(index) => table.setPageIndex(index)}
          onPageSizeChange={(size) => table.setPageSize(size)}
        />
      )}
    </div>
  );
}
