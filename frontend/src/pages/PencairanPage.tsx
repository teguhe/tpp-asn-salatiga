import { useCallback, useMemo, useState } from 'react';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { ColumnDef } from '@tanstack/react-table';
import {
  AlertCircle,
  CheckCircle2,
  FileText,
  History,
  RefreshCw,
  ShieldCheck,
  Undo2,
  Users,
} from 'lucide-react';
import { useTranslation } from 'react-i18next';

import {
  CompactDataGrid,
  DockedToolbar,
  DockedToolbarButton,
  LedgerPanel,
  SelectionDataGrid,
} from '@/components/ledger';
import { Badge } from '@/components/ui/Badge';
import { Modal } from '@/components/ui/Modal';
import { SkeletonTable } from '@/components/ui/SkeletonTable';
import { useAuth } from '@/context/AuthContext';
import { useToast } from '@/context/ToastContext';
import { api, ApiError, buildQueryString } from '@/lib/api';
import { downloadFile } from '@/lib/download';
import {
  approvedNipSet,
  buildApprovePayload,
  isRowApproved,
  summarizeSelection,
} from '@/lib/pencairan';
import { toNumber } from '@/lib/pengajuan';
import { formatDateTime } from '@/lib/format';
import { formatMoney, getCurrentPeriod } from '@/lib/tppBesaran';
import { cn } from '@/lib/utils';
import type {
  ApprovePayload,
  ApproveResponse,
  PencairanApproval,
  PencairanHistoryOption,
} from '@/types/pencairan';
import type { PaginatedResponse } from '@/types/tpp-besaran';
import type { PengajuanDetailPage, PengajuanDetailRow } from '@/types/pengajuan';

const APPROVE_ROLES = new Set(['super_admin', 'admin_utama', 'admin_kota', 'admin_opd']);
const REVOKE_ROLES = new Set(['super_admin', 'admin_utama']);
const DETAIL_PAGE_SIZE = 100;

async function fetchAllDetails(masterId: number): Promise<PengajuanDetailRow[]> {
  const first = await api.get<PengajuanDetailPage>(
    `/pengajuan/${masterId}/details${buildQueryString({ page: 1, page_size: DETAIL_PAGE_SIZE })}`,
  );
  const totalPages = Math.max(1, Math.ceil(first.total / DETAIL_PAGE_SIZE));

  if (totalPages === 1) {
    return first.items;
  }

  const rest = await Promise.all(
    Array.from({ length: totalPages - 1 }, (_, index) =>
      api.get<PengajuanDetailPage>(
        `/pengajuan/${masterId}/details${buildQueryString({
          page: index + 2,
          page_size: DETAIL_PAGE_SIZE,
        })}`,
      ),
    ),
  );

  return [first, ...rest].flatMap((page) => page.items);
}

/**
 * Penetapan Pencairan TPP (`prd.md` §5.3, design.md §6.4).
 * Tahap 1 pilih riwayat pengajuan → Tahap 2 Select All/Partial +
 * modal pernyataan → Riwayat penetapan (cetak bukti F4 & revoke).
 */
export function PencairanPage() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const canApprove = user ? APPROVE_ROLES.has(user.role) : false;
  const canRevoke = user ? REVOKE_ROLES.has(user.role) : false;

  const [periode, setPeriode] = useState(getCurrentPeriod);
  const [unitId, setUnitId] = useState('');
  const [tab, setTab] = useState<'approve' | 'history'>('approve');
  const [selectedMasterId, setSelectedMasterId] = useState<number | null>(null);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [statementAccepted, setStatementAccepted] = useState(false);
  const [approveOpen, setApproveOpen] = useState(false);
  const [revokeTarget, setRevokeTarget] = useState<PencairanApproval | null>(null);
  const [revokeReason, setRevokeReason] = useState('');

  const scopeReady = Boolean(periode && unitId.trim());

  const historyQuery = useQuery({
    queryKey: ['pencairan-history', periode, unitId],
    queryFn: () =>
      api.get<PencairanHistoryOption[]>(
        `/pencairan/history-options${buildQueryString({ periode, unit_id: unitId })}`,
      ),
    enabled: scopeReady,
  });

  const approvedNipsQuery = useQuery({
    queryKey: ['pencairan-approved-nips', periode, unitId],
    queryFn: () =>
      api.get<string[]>(
        `/pencairan/approved-nips${buildQueryString({ periode, unit_id: unitId })}`,
      ),
    enabled: scopeReady,
  });

  const detailsQuery = useQuery({
    queryKey: ['pencairan-details', selectedMasterId],
    queryFn: () => fetchAllDetails(selectedMasterId as number),
    enabled: selectedMasterId !== null,
  });

  const approvalsQuery = useQuery({
    queryKey: ['pencairan-approvals', periode, unitId],
    queryFn: () =>
      api.get<PaginatedResponse<PencairanApproval>>(
        `/pencairan/approvals${buildQueryString({
          periode,
          unit_id: unitId,
          page: 1,
          page_size: 100,
        })}`,
      ),
    enabled: scopeReady,
  });

  const approvedSet = useMemo(
    () => approvedNipSet(approvedNipsQuery.data ?? []),
    [approvedNipsQuery.data],
  );
  const details = useMemo(() => detailsQuery.data ?? [], [detailsQuery.data]);
  const selectedRows = useMemo(
    () => details.filter((detail) => selectedIds.has(String(detail.id))),
    [details, selectedIds],
  );
  const summary = useMemo(() => summarizeSelection(selectedRows), [selectedRows]);
  const selectableCount = useMemo(
    () => details.filter((detail) => !isRowApproved(detail, approvedSet)).length,
    [approvedSet, details],
  );

  const invalidate = useCallback(() => {
    void queryClient.invalidateQueries({ queryKey: ['pencairan-history'] });
    void queryClient.invalidateQueries({ queryKey: ['pencairan-approved-nips'] });
    void queryClient.invalidateQueries({ queryKey: ['pencairan-approvals'] });
    void queryClient.invalidateQueries({ queryKey: ['pengajuan-list'] });
    void queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
  }, [queryClient]);

  const handleError = useCallback(
    (error: unknown) => {
      toast({
        variant: 'error',
        title: t('toast.error'),
        description: error instanceof ApiError ? error.message : String(error),
      });
    },
    [t, toast],
  );

  const approveMutation = useMutation({
    mutationFn: (payload: ApprovePayload) =>
      api.post<ApproveResponse>('/pencairan/approve', payload),
    onSuccess: (result) => {
      setApproveOpen(false);
      setStatementAccepted(false);
      setSelectedIds(new Set());
      setSelectedMasterId(null);
      invalidate();
      toast({
        variant: 'success',
        title: t('pencairan.approvedMsg', {
          nomor: result.approval.nomor_penetapan,
          count: result.approval.total_pegawai,
        }),
      });
      setTab('history');
    },
    onError: handleError,
  });

  const revokeMutation = useMutation({
    mutationFn: (approval: PencairanApproval) =>
      api.post<PencairanApproval>(`/pencairan/${approval.id}/revoke`, {
        reason: revokeReason.trim(),
      }),
    onSuccess: () => {
      setRevokeTarget(null);
      setRevokeReason('');
      invalidate();
      toast({ variant: 'success', title: t('pencairan.revokedMsg') });
    },
    onError: handleError,
  });

  const resetScope = (nextPeriode: string, nextUnit: string) => {
    setPeriode(nextPeriode);
    setUnitId(nextUnit);
    setSelectedMasterId(null);
    setSelectedIds(new Set());
  };

  const handleSelectMaster = (masterId: number) => {
    setSelectedMasterId(masterId);
    setSelectedIds(new Set());
  };

  const handleDownloadBukti = useCallback(
    async (approval: PencairanApproval) => {
      try {
        await downloadFile(
          `/pencairan/${approval.id}/bukti?format=pdf`,
          `Bukti-Penetapan-${approval.nomor_penetapan.replace(/\//g, '-')}.pdf`,
        );
      } catch (error) {
        handleError(error);
      }
    },
    [handleError],
  );

  // --------------------------------------------------------------
  // Kolom tahap 1 — riwayat pengajuan
  // --------------------------------------------------------------
  const historyColumns = useMemo<ColumnDef<PencairanHistoryOption>[]>(
    () => [
      {
        id: 'no',
        header: () => t('pencairan.columnsStage1.no'),
        size: 44,
        cell: ({ row }) => (
          <span className="font-mono-num text-content-muted">{row.index + 1}</span>
        ),
      },
      {
        id: 'label',
        header: () => t('pencairan.columnsStage1.batch'),
        size: 220,
        cell: ({ row }) => <span className="font-medium">{row.original.label}</span>,
      },
      {
        id: 'jumlah_pegawai',
        header: () => t('pencairan.columnsStage1.jumlah'),
        size: 90,
        cell: ({ row }) => (
          <span className="font-mono-num">{row.original.jumlah_pegawai}</span>
        ),
      },
      {
        id: 'sudah_ditetapkan',
        header: () => t('pencairan.columnsStage1.sudah'),
        size: 96,
        cell: ({ row }) => (
          <span className="font-mono-num" style={{ color: 'var(--color-success)' }}>
            {row.original.sudah_ditetapkan}
          </span>
        ),
      },
      {
        id: 'belum_ditetapkan',
        header: () => t('pencairan.columnsStage1.belum'),
        size: 96,
        cell: ({ row }) => (
          <span className="font-mono-num" style={{ color: 'var(--color-warning)' }}>
            {row.original.belum_ditetapkan}
          </span>
        ),
      },
      {
        id: 'total_bruto',
        header: () => t('pencairan.columnsStage1.bruto'),
        size: 140,
        cell: ({ row }) => (
          <span className="font-mono-num">{formatMoney(row.original.total_bruto)}</span>
        ),
      },
      {
        id: 'calculated_at',
        header: () => t('pencairan.columnsStage1.calculated'),
        size: 130,
        cell: ({ row }) => (
          <span className="font-mono-num text-[11px]">
            {row.original.calculated_at ? formatDateTime(row.original.calculated_at) : '-'}
          </span>
        ),
      },
      {
        id: 'aksi',
        header: () => <span className="sr-only">{t('pencairan.columnsStage1.aksi')}</span>,
        size: 90,
        enableSorting: false,
        cell: ({ row }) => (
          <button
            type="button"
            className={cn(
              'btn h-6 px-2 text-[11px]',
              selectedMasterId === row.original.id_pengajuan && 'btn-primary',
            )}
            onClick={() => handleSelectMaster(row.original.id_pengajuan)}
          >
            {t('pencairan.pilih')}
          </button>
        ),
      },
    ],
    [selectedMasterId, t],
  );

  // --------------------------------------------------------------
  // Kolom tahap 2 — pemilihan pegawai
  // --------------------------------------------------------------
  const detailColumns = useMemo<ColumnDef<PengajuanDetailRow>[]>(
    () => [
      {
        id: 'no',
        header: () => t('pencairan.columnsDetail.no'),
        size: 42,
        cell: ({ row }) => (
          <span className="font-mono-num text-content-muted">{row.index + 1}</span>
        ),
      },
      {
        id: 'nip',
        header: () => t('pencairan.columnsDetail.nip'),
        size: 190,
        cell: ({ row }) => (
          <span className="font-mono-num text-[11.5px]">{row.original.nip}</span>
        ),
      },
      {
        id: 'nama',
        header: () => t('pencairan.columnsDetail.nama'),
        size: 200,
        cell: ({ row }) => (
          <span className="inline-flex items-center gap-1">
            <span className="truncate font-medium">{row.original.nama ?? '-'}</span>
            {row.original.jenis_asn ? (
              <Badge variant="neutral">{row.original.jenis_asn}</Badge>
            ) : null}
          </span>
        ),
      },
      {
        id: 'bruto',
        header: () => t('pencairan.columnsDetail.bruto'),
        size: 136,
        cell: ({ row }) => (
          <span className="font-mono-num">{formatMoney(row.original.tpp_diperhitungkan)}</span>
        ),
      },
      {
        id: 'pph21',
        header: () => t('pencairan.columnsDetail.pph21'),
        size: 118,
        cell: ({ row }) => (
          <span className="font-mono-num">{formatMoney(row.original.pph21_tpp)}</span>
        ),
      },
      {
        id: 'bpjs',
        header: () => t('pencairan.columnsDetail.bpjs'),
        size: 114,
        cell: ({ row }) => (
          <span className="font-mono-num">
            {formatMoney(
              toNumber(row.original.bpjs_ppu_1pct) + toNumber(row.original.bpjs_apbd_4pct),
            )}
          </span>
        ),
      },
      {
        id: 'diterima',
        header: () => t('pencairan.columnsDetail.diterima'),
        size: 136,
        cell: ({ row }) => (
          <span className="font-mono-num font-semibold text-accent">
            {formatMoney(row.original.tpp_diterima)}
          </span>
        ),
      },
      {
        id: 'status',
        header: () => t('pencairan.columnsDetail.status'),
        size: 140,
        cell: ({ row }) =>
          isRowApproved(row.original, approvedSet) ? (
            <Badge variant="success">{t('pencairan.statusApproved')}</Badge>
          ) : (
            <Badge variant="neutral">{t('pencairan.statusAvailable')}</Badge>
          ),
      },
    ],
    [approvedSet, t],
  );

  // --------------------------------------------------------------
  // Kolom riwayat penetapan
  // --------------------------------------------------------------
  const approvalColumns = useMemo<ColumnDef<PencairanApproval>[]>(
    () => [
      {
        id: 'nomor',
        header: () => t('pencairan.columnsRiwayat.nomor'),
        size: 220,
        cell: ({ row }) => (
          <span className="font-mono-num text-[11.5px] font-medium">
            {row.original.nomor_penetapan}
          </span>
        ),
      },
      {
        id: 'periode',
        header: () => t('pencairan.columnsRiwayat.periode'),
        size: 96,
        cell: ({ row }) => <span className="font-mono-num">{row.original.periode}</span>,
      },
      {
        id: 'pegawai',
        header: () => t('pencairan.columnsRiwayat.pegawai'),
        size: 90,
        cell: ({ row }) => (
          <span className="font-mono-num">{row.original.total_pegawai}</span>
        ),
      },
      {
        id: 'bruto',
        header: () => t('pencairan.columnsRiwayat.bruto'),
        size: 140,
        cell: ({ row }) => (
          <span className="font-mono-num">{formatMoney(row.original.total_bruto)}</span>
        ),
      },
      {
        id: 'diterima',
        header: () => t('pencairan.columnsRiwayat.diterima'),
        size: 140,
        cell: ({ row }) => (
          <span className="font-mono-num text-accent">
            {formatMoney(row.original.total_diterima)}
          </span>
        ),
      },
      {
        id: 'status',
        header: () => t('pencairan.columnsRiwayat.status'),
        size: 130,
        cell: ({ row }) =>
          row.original.status === 'APPROVED' ? (
            <Badge variant="success" dot>
              {t('pencairan.statusApi')}
            </Badge>
          ) : (
            <Badge variant="danger">{t('pencairan.statusRevoked')}</Badge>
          ),
      },
      {
        id: 'approved_at',
        header: () => t('pencairan.columnsRiwayat.approvedAt'),
        size: 130,
        cell: ({ row }) => (
          <span className="font-mono-num text-[11px]">
            {formatDateTime(row.original.approved_at)}
          </span>
        ),
      },
      {
        id: 'aksi',
        header: () => <span className="sr-only">{t('pencairan.columnsRiwayat.aksi')}</span>,
        size: 160,
        enableSorting: false,
        cell: ({ row }) => (
          <div className="flex items-center gap-1">
            <button
              type="button"
              className="btn h-6 px-2 text-[11px]"
              onClick={() => void handleDownloadBukti(row.original)}
            >
              <FileText className="h-3 w-3" aria-hidden="true" />
              {t('pencairan.print')}
            </button>
            {canRevoke && row.original.status === 'APPROVED' ? (
              <button
                type="button"
                className="btn btn-danger h-6 px-2 text-[11px]"
                onClick={() => {
                  setRevokeReason('');
                  setRevokeTarget(row.original);
                }}
              >
                <Undo2 className="h-3 w-3" aria-hidden="true" />
                {t('pencairan.revoke')}
              </button>
            ) : null}
          </div>
        ),
      },
    ],
    [canRevoke, handleDownloadBukti, t],
  );

  const selectedHistory = historyQuery.data?.find(
    (option) => option.id_pengajuan === selectedMasterId,
  );

  return (
    <div className="space-y-3">
      {/* Header + scope */}
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="text-page-title text-content-primary">{t('pencairan.title')}</h1>
          <p className="mt-0.5 max-w-3xl text-[12px] leading-relaxed text-content-secondary">
            {t('pencairan.description')}
          </p>
        </div>

        <div className="flex items-end gap-2">
          <label className="block">
            <span className="label">{t('pencairan.periode')}</span>
            <input
              type="month"
              value={periode}
              onChange={(event) => resetScope(event.target.value, unitId)}
              className="input h-[30px] w-[140px] font-mono-num"
            />
          </label>
          <label className="block">
            <span className="label">{t('pencairan.unitId')}</span>
            <input
              value={unitId}
              onChange={(event) => resetScope(periode, event.target.value.toUpperCase())}
              className="input h-[30px] w-[130px] font-mono-num"
              placeholder="DINKES"
            />
          </label>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap items-center gap-1 border-b border-rule" role="tablist">
        {(
          [
            { key: 'approve', label: t('pencairan.tabApprove'), icon: ShieldCheck },
            { key: 'history', label: t('pencairan.tabHistory'), icon: History },
          ] as const
        ).map((item) => {
          const Icon = item.icon;
          const active = tab === item.key;

          return (
            <button
              key={item.key}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setTab(item.key)}
              className={cn(
                '-mb-px flex items-center gap-1.5 border-b-2 px-2.5 py-1.5 text-[12px] font-medium transition-colors duration-[120ms]',
                active
                  ? 'border-accent text-accent'
                  : 'border-transparent text-content-muted hover:text-content-primary',
              )}
            >
              <Icon className="h-3.5 w-3.5" aria-hidden="true" />
              {item.label}
            </button>
          );
        })}
      </div>

      {!scopeReady ? (
        <div className="rounded-md border border-rule bg-surface p-6 text-center">
          <Users className="mx-auto h-6 w-6 text-content-muted" aria-hidden="true" />
          <p className="mt-2 text-[12.5px] text-content-secondary">
            {t('pencairan.unitRequired')}
          </p>
        </div>
      ) : tab === 'approve' ? (
        <div className="space-y-3">
          {/* Tahap 1 */}
          <LedgerPanel
            title={t('pencairan.stage1Title')}
            description={t('pencairan.stage1Description')}
            actions={
              <Badge variant="neutral">
                {t('pencairan.totalOptions', { count: historyQuery.data?.length ?? 0 })}
              </Badge>
            }
            bodyClassName="p-0"
          >
            <DockedToolbar
              search={{
                value: '',
                onChange: () => undefined,
                placeholder: t('pencairan.stage1Description'),
              }}
              trailing={
                <DockedToolbarButton
                  icon={RefreshCw}
                  onClick={() => void historyQuery.refetch()}
                  disabled={historyQuery.isFetching}
                >
                  {t('pencairan.refresh')}
                </DockedToolbarButton>
              }
            />

            {historyQuery.isLoading ? (
              <div className="p-3">
                <SkeletonTable rows={4} columns={8} />
              </div>
            ) : historyQuery.isError ? (
              <div className="flex flex-col items-center gap-2 p-8 text-center">
                <AlertCircle
                  className="h-6 w-6"
                  style={{ color: 'var(--color-danger)' }}
                  aria-hidden="true"
                />
                <p className="text-[12.5px] text-content-secondary">
                  {historyQuery.error instanceof ApiError
                    ? historyQuery.error.message
                    : t('pencairan.loadError')}
                </p>
              </div>
            ) : (
              <CompactDataGrid<PencairanHistoryOption>
                data={historyQuery.data ?? []}
                columns={historyColumns}
                getRowId={(row) => String(row.id_pengajuan)}
                initialPageSize={10}
                emptyMessage={t('pencairan.emptyHistory')}
              />
            )}
          </LedgerPanel>

          {/* Tahap 2 */}
          {selectedMasterId !== null ? (
            <LedgerPanel
              title={t('pencairan.stage2Title')}
              description={
                selectedHistory
                  ? `${selectedHistory.label} · ${t('pencairan.stage2Description', {
                      count: selectableCount,
                    })}`
                  : t('pencairan.stage2Description', { count: selectableCount })
              }
              actions={
                <Badge variant="info">
                  {t('pencairan.selectedCount', {
                    selected: selectedIds.size,
                    total: selectableCount,
                  })}
                </Badge>
              }
              bodyClassName="p-0"
            >
              <DockedToolbar
                trailing={
                  <DockedToolbarButton
                    icon={CheckCircle2}
                    variant="primary"
                    onClick={() => {
                      setStatementAccepted(false);
                      setApproveOpen(true);
                    }}
                    disabled={!canApprove || selectedIds.size === 0 || approvedNipsQuery.isLoading}
                  >
                    {t('pencairan.approveButton')}
                  </DockedToolbarButton>
                }
              >
                <DockedToolbarButton
                  icon={RefreshCw}
                  onClick={() => void detailsQuery.refetch()}
                  disabled={detailsQuery.isFetching}
                >
                  {t('pencairan.refresh')}
                </DockedToolbarButton>
              </DockedToolbar>

              {detailsQuery.isLoading ? (
                <div className="p-3">
                  <SkeletonTable rows={6} columns={8} />
                </div>
              ) : detailsQuery.isError ? (
                <div className="flex flex-col items-center gap-2 p-8 text-center">
                  <AlertCircle
                    className="h-6 w-6"
                    style={{ color: 'var(--color-danger)' }}
                    aria-hidden="true"
                  />
                  <p className="text-[12.5px] text-content-secondary">
                    {detailsQuery.error instanceof ApiError
                      ? detailsQuery.error.message
                      : t('pencairan.loadError')}
                  </p>
                </div>
              ) : (
                <SelectionDataGrid<PengajuanDetailRow>
                  data={details}
                  columns={detailColumns}
                  getRowId={(row) => String(row.id)}
                  selectedIds={selectedIds}
                  onSelectionChange={setSelectedIds}
                  isRowSelectable={(row) => !isRowApproved(row, approvedSet)}
                  isRowApproved={(row) => isRowApproved(row, approvedSet)}
                  emptyMessage={t('pencairan.emptyDetails')}
                  renderSummary={(rows) => {
                    const totals = summarizeSelection(rows);

                    return (
                      <div className="flex flex-wrap items-center gap-x-5 gap-y-1">
                        <span className="text-[11.5px] text-content-secondary">
                          {t('pencairan.selectedShort')}:{' '}
                          <span className="font-mono-num font-semibold text-content-primary">
                            {rows.length} / {selectableCount}
                          </span>
                        </span>
                        <span className="font-mono-num text-[11.5px]">
                          {t('pencairan.columnsDetail.bruto')}:{' '}
                          <strong>{formatMoney(totals.bruto)}</strong>
                        </span>
                        <span
                          className="font-mono-num text-[11.5px] font-semibold"
                          style={{ color: 'var(--accent-primary)' }}
                        >
                          {t('pencairan.columnsDetail.diterima')}:{' '}
                          {formatMoney(totals.diterima)}
                        </span>
                      </div>
                    );
                  }}
                />
              )}
            </LedgerPanel>
          ) : (
            <div className="rounded-md border border-dashed border-rule bg-surface p-6 text-center">
              <p className="text-[12.5px] text-content-secondary">
                {t('pencairan.chooseHistory')}
              </p>
            </div>
          )}
        </div>
      ) : (
        /* Tab riwayat penetapan */
        <LedgerPanel
          title={t('pencairan.riwayatTitle')}
          description={t('pencairan.riwayatDescription')}
          actions={
            <Badge variant="neutral">
              {t('pencairan.totalOptions', {
                count: approvalsQuery.data?.items.length ?? 0,
              })}
            </Badge>
          }
          bodyClassName="p-0"
        >
          <DockedToolbar
            trailing={
              <DockedToolbarButton
                icon={RefreshCw}
                onClick={() => void approvalsQuery.refetch()}
                disabled={approvalsQuery.isFetching}
              >
                {t('pencairan.refresh')}
              </DockedToolbarButton>
            }
          />

          {approvalsQuery.isLoading ? (
            <div className="p-3">
              <SkeletonTable rows={5} columns={8} />
            </div>
          ) : approvalsQuery.isError ? (
            <div className="flex flex-col items-center gap-2 p-8 text-center">
              <AlertCircle
                className="h-6 w-6"
                style={{ color: 'var(--color-danger)' }}
                aria-hidden="true"
              />
              <p className="text-[12.5px] text-content-secondary">{t('pencairan.loadError')}</p>
            </div>
          ) : (
            <CompactDataGrid<PencairanApproval>
              data={approvalsQuery.data?.items ?? []}
              columns={approvalColumns}
              getRowId={(row) => String(row.id)}
              frozenColumns={1}
              initialPageSize={10}
              emptyMessage={t('pencairan.emptyApprovals')}
            />
          )}
        </LedgerPanel>
      )}

      {/* Modal pernyataan Admin OPD */}
      <Modal
        open={approveOpen}
        onClose={() => setApproveOpen(false)}
        title={t('pencairan.statementTitle')}
        size="md"
        footer={
          <>
            <button type="button" className="btn" onClick={() => setApproveOpen(false)}>
              {t('common.cancel')}
            </button>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() =>
                approveMutation.mutate({
                  ...buildApprovePayload(selectedMasterId as number, selectedIds),
                  statement_accepted: true,
                })
              }
              disabled={!statementAccepted || approveMutation.isPending}
            >
              {t('pencairan.submit')}
            </button>
          </>
        }
      >
        <div className="space-y-3">
          <div className="grid gap-2 sm:grid-cols-3">
            <div className="rounded-sm border border-rule bg-surface-alt px-2.5 py-1.5">
              <p className="text-[10.5px] uppercase tracking-[0.05em] text-content-muted">
                {t('pencairan.selectedShort')}
              </p>
              <p className="font-mono-num text-[14px] font-bold">
                {summary.count} / {selectableCount}
              </p>
            </div>
            <div className="rounded-sm border border-rule bg-surface-alt px-2.5 py-1.5">
              <p className="text-[10.5px] uppercase tracking-[0.05em] text-content-muted">
                {t('pencairan.columnsDetail.bruto')}
              </p>
              <p className="font-mono-num text-[14px] font-bold">
                Rp {formatMoney(summary.bruto)}
              </p>
            </div>
            <div className="rounded-sm border border-rule bg-accent-subtle px-2.5 py-1.5">
              <p className="text-[10.5px] uppercase tracking-[0.05em] text-content-muted">
                {t('pencairan.columnsDetail.diterima')}
              </p>
              <p className="font-mono-num text-[14px] font-bold text-accent">
                Rp {formatMoney(summary.diterima)}
              </p>
            </div>
          </div>

          <p className="rounded-sm border border-rule bg-surface px-2.5 py-2 text-[11.5px] leading-relaxed text-content-secondary">
            {t('pencairan.statementText')}
          </p>

          <label className="flex items-start gap-2 rounded-sm border border-rule px-2.5 py-2">
            <input
              type="checkbox"
              checked={statementAccepted}
              onChange={(event) => setStatementAccepted(event.target.checked)}
              className="mt-0.5 h-3.5 w-3.5 accent-[color:var(--accent-primary)]"
            />
            <span className="text-[11.5px] leading-relaxed text-content-secondary">
              {t('pencairan.statementCheck')}
            </span>
          </label>
        </div>
      </Modal>

      {/* Modal Revoke */}
      <Modal
        open={revokeTarget !== null}
        onClose={() => setRevokeTarget(null)}
        title={t('pencairan.revokeTitle')}
        size="sm"
        footer={
          <>
            <button type="button" className="btn" onClick={() => setRevokeTarget(null)}>
              {t('common.cancel')}
            </button>
            <button
              type="button"
              className="btn btn-danger"
              onClick={() => {
                if (revokeTarget) {
                  revokeMutation.mutate(revokeTarget);
                }
              }}
              disabled={revokeReason.trim().length < 5 || revokeMutation.isPending}
            >
              {t('pencairan.revokeConfirm')}
            </button>
          </>
        }
      >
        <div className="space-y-2.5">
          <p className="text-[12px] leading-relaxed text-content-secondary">
            {t('pencairan.revokeMessage', {
              nomor: revokeTarget?.nomor_penetapan ?? '',
            })}
          </p>
          <label className="block">
            <span className="label">{t('pencairan.revokeReason')}</span>
            <textarea
              value={revokeReason}
              onChange={(event) => setRevokeReason(event.target.value)}
              className="input h-auto min-h-[60px] py-1.5"
              maxLength={500}
            />
          </label>
        </div>
      </Modal>
    </div>
  );
}
