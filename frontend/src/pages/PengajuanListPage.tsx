import { useMemo, useState } from 'react';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { ColumnDef } from '@tanstack/react-table';
import { AlertCircle, FilePlus2, Lock, LockOpen, RefreshCw } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { Link, useNavigate } from 'react-router-dom';

import {
  CompactDataGrid,
  DockedToolbar,
  DockedToolbarButton,
  LedgerPanel,
} from '@/components/ledger';
import { Badge } from '@/components/ui/Badge';
import { Modal } from '@/components/ui/Modal';
import { SkeletonTable } from '@/components/ui/SkeletonTable';
import { useAuth } from '@/context/AuthContext';
import { useToast } from '@/context/ToastContext';
import { api, ApiError, buildQueryString } from '@/lib/api';
import { formatMoney, getCurrentPeriod } from '@/lib/tppBesaran';
import { cn } from '@/lib/utils';
import type { PaginatedResponse } from '@/types/tpp-besaran';
import type {
  GeneratePengajuanPayload,
  GeneratePengajuanResponse,
  JenisPengajuan,
  PengajuanMasterRow,
} from '@/types/pengajuan';

const WRITE_ROLES = new Set(['super_admin', 'admin_utama', 'admin_kota', 'admin_opd']);

type StatusFilter = 'all' | 'draft' | 'locked';

/**
 * Halaman daftar pengajuan TPP per OPD (`prd.md` §5.2).
 * Filter periode/OPD/status, Generate Data, Lock/Unlock, dan tautan detail.
 */
export function PengajuanListPage() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const canWrite = user ? WRITE_ROLES.has(user.role) : false;

  const [periode, setPeriode] = useState(getCurrentPeriod);
  const [unitId, setUnitId] = useState('');
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all');
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [generateOpen, setGenerateOpen] = useState(false);
  const [form, setForm] = useState({
    periode: getCurrentPeriod(),
    unitId: '',
    jenis: 'INDUK' as JenisPengajuan,
    keterangan: '',
  });

  const statusLock = statusFilter === 'all' ? undefined : statusFilter === 'locked';

  const listQuery = useQuery({
    queryKey: ['pengajuan-list', periode, unitId, statusFilter, page, pageSize],
    queryFn: () =>
      api.get<PaginatedResponse<PengajuanMasterRow>>(
        `/pengajuan${buildQueryString({
          periode,
          unit_id: unitId,
          status_lock: statusLock,
          page,
          page_size: pageSize,
        })}`,
      ),
    placeholderData: (previousData) => previousData,
  });

  const rows = useMemo(() => listQuery.data?.items ?? [], [listQuery.data]);
  const meta = listQuery.data?.meta;

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ['pengajuan-list'] });
    void queryClient.invalidateQueries({ queryKey: ['pengajuan-detail'] });
  };

  const handleError = (error: unknown) => {
    toast({
      variant: 'error',
      title: t('toast.error'),
      description: error instanceof ApiError ? error.message : String(error),
    });
  };

  const generateMutation = useMutation({
    mutationFn: (payload: GeneratePengajuanPayload) =>
      api.post<GeneratePengajuanResponse>('/pengajuan/generate', payload),
    onSuccess: (result) => {
      setGenerateOpen(false);
      invalidate();
      toast({
        variant: 'success',
        title: t('pengajuan.generated', { count: result.jumlah_detail }),
      });
      navigate(`/proses/pengajuan/${result.id}`);
    },
    onError: handleError,
  });

  const lockMutation = useMutation({
    mutationFn: (row: PengajuanMasterRow) =>
      api.patch<PengajuanMasterRow>(`/pengajuan/${row.id}/lock`, {
        status_lock: !row.status_lock,
        reason: null,
      }),
    onSuccess: () => {
      invalidate();
      toast({ variant: 'success', title: t('pengajuan.lockUpdated') });
    },
    onError: handleError,
  });

  const columns = useMemo<ColumnDef<PengajuanMasterRow>[]>(
    () => [
      {
        id: 'no',
        header: () => t('pengajuan.columns.no'),
        size: 44,
        cell: ({ row }) => (
          <span className="font-mono-num text-content-muted">
            {((meta?.page ?? 1) - 1) * (meta?.page_size ?? pageSize) + row.index + 1}
          </span>
        ),
      },
      {
        id: 'periode',
        header: () => t('pengajuan.columns.periode'),
        size: 96,
        cell: ({ row }) => <span className="font-mono-num">{row.original.periode}</span>,
      },
      {
        id: 'unit_id',
        header: () => t('pengajuan.columns.opd'),
        size: 120,
        cell: ({ row }) => <span className="font-mono-num font-medium">{row.original.unit_id}</span>,
      },
      {
        id: 'batch',
        header: () => t('pengajuan.columns.batch'),
        size: 120,
        cell: ({ row }) => (
          <span className="inline-flex items-center gap-1">
            <span className="font-mono-num">#{row.original.batch_no}</span>
            <Badge variant={row.original.jenis_pengajuan === 'INDUK' ? 'neutral' : 'warning'}>
              {row.original.jenis_pengajuan}
            </Badge>
          </span>
        ),
      },
      {
        id: 'jumlah_detail',
        header: () => t('pengajuan.columns.detail'),
        size: 86,
        cell: ({ row }) => <span className="font-mono-num">{row.original.jumlah_detail}</span>,
      },
      {
        id: 'total_bruto',
        header: () => t('pengajuan.columns.bruto'),
        size: 136,
        cell: ({ row }) => (
          <span className="font-mono-num">{formatMoney(row.original.total_bruto)}</span>
        ),
      },
      {
        id: 'total_pph21',
        header: () => t('pengajuan.columns.pph21'),
        size: 120,
        cell: ({ row }) => (
          <span className="font-mono-num">{formatMoney(row.original.total_pph21)}</span>
        ),
      },
      {
        id: 'total_bpjs',
        header: () => t('pengajuan.columns.bpjs'),
        size: 120,
        cell: ({ row }) => (
          <span className="font-mono-num">{formatMoney(row.original.total_bpjs)}</span>
        ),
      },
      {
        id: 'total_diterima',
        header: () => t('pengajuan.columns.diterima'),
        size: 136,
        cell: ({ row }) => (
          <span className="font-mono-num text-accent">
            {formatMoney(row.original.total_diterima)}
          </span>
        ),
      },
      {
        id: 'status',
        header: () => t('pengajuan.columns.status'),
        size: 104,
        cell: ({ row }) =>
          row.original.status_lock ? (
            <Badge variant="success" icon={<Lock className="h-3 w-3" aria-hidden="true" />}>
              {t('pengajuan.statusLocked')}
            </Badge>
          ) : (
            <Badge variant="warning">{t('pengajuan.statusDraft')}</Badge>
          ),
      },
      {
        id: 'aksi',
        header: () => <span className="sr-only">{t('pengajuan.columns.aksi')}</span>,
        size: 150,
        enableSorting: false,
        cell: ({ row }) => (
          <div className="flex items-center gap-1">
            <Link to={`/proses/pengajuan/${row.original.id}`} className="btn h-6 px-2 text-[11px]">
              {t('pengajuan.detail')}
            </Link>
            <button
              type="button"
              className="btn h-6 px-2 text-[11px]"
              onClick={() => lockMutation.mutate(row.original)}
              disabled={!canWrite || lockMutation.isPending}
            >
              {row.original.status_lock ? (
                <>
                  <LockOpen className="h-3 w-3" aria-hidden="true" />
                  {t('pengajuan.unlock')}
                </>
              ) : (
                <>
                  <Lock className="h-3 w-3" aria-hidden="true" />
                  {t('pengajuan.lock')}
                </>
              )}
            </button>
          </div>
        ),
      },
    ],
    [canWrite, lockMutation, meta?.page, meta?.page_size, pageSize, t],
  );

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="text-page-title text-content-primary">{t('pengajuan.title')}</h1>
          <p className="mt-0.5 max-w-3xl text-[12px] leading-relaxed text-content-secondary">
            {t('pengajuan.description')}
          </p>
        </div>

        <div className="flex items-end gap-2">
          <label className="block">
            <span className="label">{t('pengajuan.periode')}</span>
            <input
              type="month"
              value={periode}
              onChange={(event) => {
                setPeriode(event.target.value);
                setPage(1);
              }}
              className="input h-[30px] w-[140px] font-mono-num"
            />
          </label>
          <label className="block">
            <span className="label">{t('pengajuan.unitId')}</span>
            <input
              value={unitId}
              onChange={(event) => {
                setUnitId(event.target.value.toUpperCase());
                setPage(1);
              }}
              className="input h-[30px] w-[120px] font-mono-num"
              placeholder="DINKES"
            />
          </label>
          <label className="block">
            <span className="label">{t('pengajuan.columns.status')}</span>
            <select
              value={statusFilter}
              onChange={(event) => {
                setStatusFilter(event.target.value as StatusFilter);
                setPage(1);
              }}
              className="input h-[30px] w-[130px] cursor-pointer text-[12px]"
            >
              <option value="all">{t('common.all')}</option>
              <option value="draft">{t('pengajuan.statusDraft')}</option>
              <option value="locked">{t('pengajuan.statusLocked')}</option>
            </select>
          </label>
        </div>
      </div>

      <LedgerPanel
        title={t('pengajuan.panelTitle')}
        description={t('pengajuan.panelDescription', { total: meta?.total ?? 0 })}
        actions={<Badge variant="neutral">{t('pengajuan.columns.batch')}</Badge>}
        bodyClassName="p-0"
      >
        <DockedToolbar
          search={{
            value: search,
            onChange: setSearch,
            placeholder: t('pengajuan.searchPlaceholder'),
          }}
        >
          {canWrite ? (
            <DockedToolbarButton
              icon={FilePlus2}
              variant="primary"
              onClick={() => {
                setForm({ ...form, periode });
                setGenerateOpen(true);
              }}
            >
              {t('pengajuan.generate')}
            </DockedToolbarButton>
          ) : null}
          <DockedToolbarButton
            icon={RefreshCw}
            onClick={() => void listQuery.refetch()}
            disabled={listQuery.isFetching}
          >
            {t('pengajuan.refresh')}
          </DockedToolbarButton>
        </DockedToolbar>

        {listQuery.isLoading ? (
          <div className="p-3">
            <SkeletonTable rows={6} columns={9} />
          </div>
        ) : listQuery.isError ? (
          <div className="flex flex-col items-center gap-2 p-8 text-center">
            <AlertCircle
              className="h-6 w-6"
              style={{ color: 'var(--color-danger)' }}
              aria-hidden="true"
            />
            <p className="text-[12.5px] text-content-secondary">
              {listQuery.error instanceof ApiError
                ? listQuery.error.message
                : t('pengajuan.loadError')}
            </p>
            <button type="button" className="btn" onClick={() => void listQuery.refetch()}>
              {t('pengajuan.refresh')}
            </button>
          </div>
        ) : (
          <CompactDataGrid<PengajuanMasterRow>
            data={rows.filter((row) =>
              search.trim()
                ? row.unit_id.toLowerCase().includes(search.trim().toLowerCase())
                : true,
            )}
            columns={columns}
            frozenColumns={3}
            getRowId={(row) => String(row.id)}
            emptyMessage={t('pengajuan.empty')}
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

      {/* Modal Generate Data */}
      <Modal
        open={generateOpen}
        onClose={() => setGenerateOpen(false)}
        title={t('pengajuan.generateTitle')}
        size="md"
        footer={
          <>
            <button type="button" className="btn" onClick={() => setGenerateOpen(false)}>
              {t('common.cancel')}
            </button>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() =>
                generateMutation.mutate({
                  periode: form.periode,
                  unit_id: form.unitId.trim().toUpperCase(),
                  jenis_pengajuan: form.jenis,
                  keterangan: form.keterangan || null,
                })
              }
              disabled={
                generateMutation.isPending || !form.unitId.trim() || !form.periode
              }
            >
              {t('pengajuan.submit')}
            </button>
          </>
        }
      >
        <div className="space-y-2.5">
          <div className="grid gap-2 sm:grid-cols-2">
            <label className="block">
              <span className="label">{t('pengajuan.periode')}</span>
              <input
                type="month"
                value={form.periode}
                onChange={(event) => setForm({ ...form, periode: event.target.value })}
                className="input font-mono-num"
              />
            </label>
            <label className="block">
              <span className="label">{t('pengajuan.unitId')}</span>
              <input
                value={form.unitId}
                onChange={(event) =>
                  setForm({ ...form, unitId: event.target.value.toUpperCase() })
                }
                className="input font-mono-num"
                placeholder="DINKES"
              />
            </label>
            <label className="block">
              <span className="label">{t('pengajuan.jenis')}</span>
              <select
                value={form.jenis}
                onChange={(event) =>
                  setForm({ ...form, jenis: event.target.value as JenisPengajuan })
                }
                className="input cursor-pointer"
              >
                <option value="INDUK">{t('pengajuan.jenisInduk')}</option>
                <option value="SUSULAN">{t('pengajuan.jenisSusulan')}</option>
                <option value="REVISI">{t('pengajuan.jenisRevisi')}</option>
              </select>
            </label>
          </div>
          <label className="block">
            <span className="label">{t('pengajuan.keterangan')}</span>
            <textarea
              value={form.keterangan}
              onChange={(event) => setForm({ ...form, keterangan: event.target.value })}
              className={cn('input h-auto min-h-[52px] py-1.5')}
              maxLength={500}
            />
          </label>
          <p className="text-[11px] text-content-muted">{t('pengajuan.generateHint')}</p>
        </div>
      </Modal>
    </div>
  );
}
