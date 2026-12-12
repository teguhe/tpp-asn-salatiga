import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react';

import {
  flexRender,
  getCoreRowModel,
  getPaginationRowModel,
  useReactTable,
  type ColumnDef,
  type Table,
} from '@tanstack/react-table';
import { useTranslation } from 'react-i18next';

import { SkeletonTable } from '@/components/ui/SkeletonTable';
import { cn } from '@/lib/utils';
import { usePrintMode } from '@/lib/usePrintMode';

import { Pagination } from './Pagination';

const DEFAULT_PAGE_SIZE = 25;

interface IndeterminateCheckboxProps {
  checked: boolean;
  indeterminate?: boolean;
  disabled?: boolean;
  onChange: () => void;
  label: string;
}

function IndeterminateCheckbox({
  checked,
  indeterminate = false,
  disabled = false,
  onChange,
  label,
}: IndeterminateCheckboxProps) {
  const ref = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (ref.current) {
      ref.current.indeterminate = indeterminate;
    }
  }, [indeterminate]);

  return (
    <input
      ref={ref}
      type="checkbox"
      checked={checked}
      disabled={disabled}
      onChange={onChange}
      aria-label={label}
      className="h-3.5 w-3.5 cursor-pointer accent-[color:var(--accent-primary)] disabled:cursor-not-allowed disabled:opacity-40"
    />
  );
}

export interface SelectionDataGridProps<TData> {
  data: TData[];
  columns: ColumnDef<TData>[];
  /** Ambil id stabil per baris. */
  getRowId: (row: TData) => string;
  /** Id baris yang terpilih (controlled). */
  selectedIds: Set<string>;
  onSelectionChange: (next: Set<string>) => void;
  /** Baris yang boleh dicentang (default: semua). */
  isRowSelectable?: (row: TData) => boolean;
  /** Baris yang tampil "sudah ditetapkan" (badge & disabled). */
  isRowApproved?: (row: TData) => boolean;
  /** Render ringkasan live (jumlah terpilih, total bruto, total diterima). */
  renderSummary?: (selectedRows: TData[], allSelectableRows: TData[]) => ReactNode;
  isLoading?: boolean;
  initialPageSize?: number;
  /** Jumlah kolom data yang dibekukan (di samping kolom checkbox). */
  frozenColumns?: number;
  emptyMessage?: string;
  className?: string;
  maxHeight?: string;
}

/**
 * Grid seleksi untuk Form Penetapan Pencairan TPP (design.md §6.4).
 * - Checkbox Select All hanya memilih baris `eligible`.
 * - Baris `APPROVED` tampil muted, checkbox disabled, badge hijau.
 * - Sticky selection summary bar memperbarui hitungan real-time.
 */
export function SelectionDataGrid<TData>({
  data,
  columns,
  getRowId,
  selectedIds,
  onSelectionChange,
  isRowSelectable,
  isRowApproved,
  renderSummary,
  isLoading = false,
  initialPageSize = DEFAULT_PAGE_SIZE,
  frozenColumns = 0,
  emptyMessage,
  className,
  maxHeight = 'calc(100vh - 380px)',
}: SelectionDataGridProps<TData>) {
  const { t } = useTranslation();
  const isPrinting = usePrintMode();

  const [pagination, setPagination] = useState({ pageIndex: 0, pageSize: initialPageSize });

  const toggleRow = (id: string) => {
    const next = new Set(selectedIds);

    if (next.has(id)) {
      next.delete(id);
    } else {
      next.add(id);
    }

    onSelectionChange(next);
  };

  const toggleAll = (table: Table<TData>) => {
    const selectableRows = table
      .getPrePaginationRowModel()
      .rows.filter((row) => (isRowSelectable ? isRowSelectable(row.original) : true));

    const allSelected = selectableRows.every((row) => selectedIds.has(getRowId(row.original)));
    const next = new Set(selectedIds);

    for (const row of selectableRows) {
      const id = getRowId(row.original);

      if (allSelected) {
        next.delete(id);
      } else {
        next.add(id);
      }
    }

    onSelectionChange(next);
  };

  const selectionColumn = useMemo<ColumnDef<TData>>(
    () => ({
      id: '_select',
      size: 34,
      enableSorting: false,
      header: ({ table }) => {
        const selectableRows = table
          .getPrePaginationRowModel()
          .rows.filter((row) => (isRowSelectable ? isRowSelectable(row.original) : true));

        const selectedCount = selectableRows.filter((row) =>
          selectedIds.has(getRowId(row.original)),
        ).length;

        const allSelected = selectableRows.length > 0 && selectedCount === selectableRows.length;
        const someSelected = selectedCount > 0 && !allSelected;

        return (
          <IndeterminateCheckbox
            checked={allSelected}
            indeterminate={someSelected}
            disabled={selectableRows.length === 0}
            onChange={() => toggleAll(table)}
            label={t('grid.selectAll')}
          />
        );
      },
      cell: ({ row }) => {
        const id = getRowId(row.original);
        const selectable = isRowSelectable ? isRowSelectable(row.original) : true;
        const approved = isRowApproved ? isRowApproved(row.original) : false;

        return (
          <IndeterminateCheckbox
            checked={approved || selectedIds.has(id)}
            disabled={!selectable || approved}
            onChange={() => toggleRow(id)}
            label={t('grid.selectRow')}
          />
        );
      },
    }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [selectedIds, isRowSelectable, isRowApproved, getRowId, t],
  );

  const allColumns = useMemo<ColumnDef<TData>[]>(
    () => [selectionColumn, ...columns],
    [selectionColumn, columns],
  );

  const table = useReactTable<TData>({
    data,
    columns: allColumns,
    state: { pagination },
    onPaginationChange: setPagination,
    getCoreRowModel: getCoreRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
    getRowId: (originalRow) => getRowId(originalRow),
    defaultColumn: { size: 160, minSize: 56 },
  });

  const visibleLeafColumns = table.getVisibleLeafColumns();
  const frozenOffsets = new Map<string, number>();

  let offsetAccumulator = 0;

  for (const column of visibleLeafColumns.slice(0, frozenColumns + 1)) {
    frozenOffsets.set(column.id, offsetAccumulator);
    offsetAccumulator += column.getSize();
  }

  const rows = isPrinting ? table.getPrePaginationRowModel().rows : table.getRowModel().rows;
  const allRows = table.getPrePaginationRowModel().rows.map((row) => row.original);
  const selectableRows = allRows.filter((row) => (isRowSelectable ? isRowSelectable(row) : true));
  const selectedRows = allRows.filter((row) => selectedIds.has(getRowId(row)));

  if (isLoading) {
    return (
      <div className={className}>
        <SkeletonTable rows={6} columns={Math.max(visibleLeafColumns.length, 5)} />
      </div>
    );
  }

  return (
    <div className={cn('flex min-w-0 flex-col', className)}>
      <div
        className="print-area relative flex min-h-0 flex-col overflow-auto scrollbar-thin print:max-h-none print:overflow-visible"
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
                      {header.isPlaceholder
                        ? null
                        : flexRender(header.column.columnDef.header, header.getContext())}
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
              rows.map((row) => {
                const approved = isRowApproved ? isRowApproved(row.original) : false;

                return (
                  <tr
                    key={row.id}
                    className={cn(
                      'h-row border-b border-rule transition-colors duration-[120ms]',
                      approved
                        ? 'bg-surface-alt/70 text-content-muted'
                        : row.index % 2 === 1
                          ? 'bg-surface-alt/40'
                          : 'bg-surface',
                      !approved && 'hover:bg-accent-subtle/50',
                    )}
                  >
                    {row.getVisibleCells().map((cell) => {
                      const isFrozen = frozenOffsets.has(cell.column.id);

                      return (
                        <td
                          key={cell.id}
                          className={cn(
                            'overflow-hidden text-ellipsis whitespace-nowrap border-r border-rule px-2 align-middle text-grid-cell last:border-r-0',
                            isFrozen && 'sticky z-[5] bg-inherit',
                          )}
                          style={{
                            width: cell.column.getSize(),
                            left: isFrozen ? frozenOffsets.get(cell.column.id) : undefined,
                            paddingTop: 'var(--grid-cell-padding-y)',
                            paddingBottom: 'var(--grid-cell-padding-y)',
                          }}
                        >
                          {flexRender(cell.column.columnDef.cell, cell.getContext())}
                        </td>
                      );
                    })}
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Sticky selection summary bar (design.md §6.4) */}
      <div className="sticky bottom-0 z-10 flex flex-wrap items-center gap-x-5 gap-y-1 border-t-2 border-rule-strong bg-surface-alt px-2.5 py-1.5">
        {renderSummary ? (
          renderSummary(selectedRows, selectableRows)
        ) : (
          <p className="text-[11.5px] text-content-secondary">
            {t('grid.selected')}:{' '}
            <span className="font-mono-num font-semibold text-content-primary">
              {selectedRows.length} / {selectableRows.length}
            </span>{' '}
            ASN
          </p>
        )}
      </div>

      {isPrinting ? null : (
        <Pagination
          pageIndex={table.getState().pagination.pageIndex}
          pageSize={table.getState().pagination.pageSize}
          pageCount={Math.max(table.getPageCount(), 1)}
          totalRows={table.getPrePaginationRowModel().rows.length}
          onPageIndexChange={(index) => table.setPageIndex(index)}
          onPageSizeChange={(size) => table.setPageSize(size)}
        />
      )}
    </div>
  );
}
