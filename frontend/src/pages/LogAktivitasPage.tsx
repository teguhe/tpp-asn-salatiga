import { useMemo, useState } from 'react';

import { useQuery } from '@tanstack/react-query';
import type { ColumnDef } from '@tanstack/react-table';
import { AlertCircle, RefreshCw } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import {
  CompactDataGrid,
  DockedToolbar,
  DockedToolbarButton,
  LedgerPanel,
} from '@/components/ledger';
import { Badge } from '@/components/ui/Badge';
import { SkeletonTable } from '@/components/ui/SkeletonTable';
import { api, buildQueryString } from '@/lib/api';
import { formatDateTime } from '@/lib/format';
import type { PaginatedResponse } from '@/types/tpp-besaran';
import type { ActivityLogRow } from '@/types/monitoring';

const ACTION_VARIANT: Record<string, 'success' | 'warning' | 'danger' | 'info' | 'neutral'> = {
  LOGIN: 'success',
  LOGOUT: 'neutral',
  CREATE_USER: 'info',
  UPDATE_USER: 'info',
  DELETE: 'danger',
  REVOKE: 'danger',
  IMPORT: 'info',
  SYNC: 'info',
};

function variantFor(action: string): 'success' | 'warning' | 'danger' | 'info' | 'neutral' {
  if (ACTION_VARIANT[action]) {
    return ACTION_VARIANT[action];
  }

  if (action.includes('DELETE') || action.includes('REVOKE')) {
    return 'danger';
  }

  if (action.includes('UPDATE') || action.includes('LOCK')) {
    return 'warning';
  }

  if (action.startsWith('IMPORT') || action.startsWith('SYNC')) {
    return 'info';
  }

  return 'neutral';
}

/**
 * Log Aktivitas Pengguna (audit trail, `prd.md` §5.6).
 * Filter modul/aksi/email/rentang tanggal + pagination server-side.
 */
export function LogAktivitasPage() {
  const { t } = useTranslation();

  const [module, setModule] = useState('');
  const [action, setAction] = useState('');
  const [userEmail, setUserEmail] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);

  const query = buildQueryString({
    page,
    page_size: pageSize,
    module: module || undefined,
    action: action || undefined,
    user_email: userEmail || undefined,
    date_from: dateFrom ? `${dateFrom}T00:00:00` : undefined,
    date_to: dateTo ? `${dateTo}T23:59:59` : undefined,
  });

  const logsQuery = useQuery({
    queryKey: ['activity-logs', module, action, userEmail, dateFrom, dateTo, page, pageSize],
    queryFn: () =>
      api.get<PaginatedResponse<ActivityLogRow>>(`/audit/activity-logs${query}`),
    placeholderData: (previousData) => previousData,
  });

  const rows = useMemo(() => logsQuery.data?.items ?? [], [logsQuery.data]);
  const meta = logsQuery.data?.meta;

  const columns = useMemo<ColumnDef<ActivityLogRow>[]>(
    () => [
      {
        id: 'waktu',
        header: () => t('logAktivitas.columns.waktu'),
        size: 140,
        cell: ({ row }) => (
          <span className="font-mono-num text-[11px]">
            {formatDateTime(row.original.created_at)}
          </span>
        ),
      },
      {
        id: 'user_email',
        header: () => t('logAktivitas.columns.user'),
        size: 200,
        cell: ({ row }) => (
          <span className="truncate text-[11.5px]">{row.original.user_email ?? '-'}</span>
        ),
      },
      {
        id: 'role',
        header: () => t('logAktivitas.columns.role'),
        size: 110,
        cell: ({ row }) => <Badge variant="neutral">{row.original.role ?? '-'}</Badge>,
      },
      {
        id: 'action',
        header: () => t('logAktivitas.columns.aksi'),
        size: 150,
        cell: ({ row }) => (
          <Badge variant={variantFor(row.original.action)}>{row.original.action}</Badge>
        ),
      },
      {
        id: 'module',
        header: () => t('logAktivitas.columns.modul'),
        size: 150,
        cell: ({ row }) => (
          <span className="font-mono-num text-[11px]">{row.original.module}</span>
        ),
      },
      {
        id: 'target_id',
        header: () => t('logAktivitas.columns.target'),
        size: 120,
        cell: ({ row }) => (
          <span className="font-mono-num text-[11px]">{row.original.target_id ?? '-'}</span>
        ),
      },
      {
        id: 'ip_address',
        header: () => t('logAktivitas.columns.ip'),
        size: 110,
        cell: ({ row }) => (
          <span className="font-mono-num text-[11px]">{row.original.ip_address ?? '-'}</span>
        ),
      },
    ],
    [t],
  );

  const resetPage = () => setPage(1);

  return (
    <div className="space-y-3">
      <div>
        <h1 className="text-page-title text-content-primary">{t('logAktivitas.title')}</h1>
        <p className="mt-0.5 max-w-3xl text-[12px] leading-relaxed text-content-secondary">
          {t('logAktivitas.description')}
        </p>
      </div>

      <div className="flex flex-wrap items-end gap-2 rounded-md border border-rule bg-surface p-2.5">
        <label className="block">
          <span className="label">{t('logAktivitas.filters.module')}</span>
          <input
            value={module}
            onChange={(event) => {
              setModule(event.target.value);
              resetPage();
            }}
            className="input h-[30px] w-[150px] font-mono-num text-[11.5px]"
            placeholder="masters.ptkp"
          />
        </label>
        <label className="block">
          <span className="label">{t('logAktivitas.filters.action')}</span>
          <input
            value={action}
            onChange={(event) => {
              setAction(event.target.value.toUpperCase());
              resetPage();
            }}
            className="input h-[30px] w-[150px] font-mono-num text-[11.5px]"
            placeholder="IMPORT_PTKP"
          />
        </label>
        <label className="block">
          <span className="label">{t('logAktivitas.filters.userEmail')}</span>
          <input
            value={userEmail}
            onChange={(event) => {
              setUserEmail(event.target.value);
              resetPage();
            }}
            className="input h-[30px] w-[180px] text-[11.5px]"
            placeholder="teguhe@gmail.com"
          />
        </label>
        <label className="block">
          <span className="label">{t('logAktivitas.filters.dateFrom')}</span>
          <input
            type="date"
            value={dateFrom}
            onChange={(event) => {
              setDateFrom(event.target.value);
              resetPage();
            }}
            className="input h-[30px] w-[140px] font-mono-num"
          />
        </label>
        <label className="block">
          <span className="label">{t('logAktivitas.filters.dateTo')}</span>
          <input
            type="date"
            value={dateTo}
            onChange={(event) => {
              setDateTo(event.target.value);
              resetPage();
            }}
            className="input h-[30px] w-[140px] font-mono-num"
          />
        </label>
      </div>

      <LedgerPanel
        title={t('logAktivitas.panelTitle')}
        description={t('logAktivitas.panelDescription', { total: meta?.total ?? 0 })}
        bodyClassName="p-0"
      >
        <DockedToolbar
          trailing={
            <DockedToolbarButton
              icon={RefreshCw}
              onClick={() => void logsQuery.refetch()}
              disabled={logsQuery.isFetching}
            >
              {t('logAktivitas.refresh')}
            </DockedToolbarButton>
          }
        />

        {logsQuery.isLoading ? (
          <div className="p-3">
            <SkeletonTable rows={8} columns={7} />
          </div>
        ) : logsQuery.isError ? (
          <div className="flex flex-col items-center gap-2 p-8 text-center">
            <AlertCircle
              className="h-6 w-6"
              style={{ color: 'var(--color-danger)' }}
              aria-hidden="true"
            />
            <p className="text-[12.5px] text-content-secondary">{t('logAktivitas.loadError')}</p>
            <button type="button" className="btn" onClick={() => void logsQuery.refetch()}>
              {t('logAktivitas.refresh')}
            </button>
          </div>
        ) : (
          <CompactDataGrid<ActivityLogRow>
            data={rows}
            columns={columns}
            frozenColumns={2}
            getRowId={(row) => String(row.id)}
            emptyMessage={t('logAktivitas.empty')}
            manualPagination={{
              pageIndex: (meta?.page ?? 1) - 1,
              pageSize: meta?.page_size ?? pageSize,
              pageCount: meta?.total_pages ?? 1,
              totalRows: meta?.total ?? 0,
              onPageIndexChange: (index) => setPage(index + 1),
              onPageSizeChange: (size) => {
                setPageSize(size);
                setPage(1);
              },
            }}
          />
        )}
      </LedgerPanel>
    </div>
  );
}
