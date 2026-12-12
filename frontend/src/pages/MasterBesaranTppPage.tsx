import { useCallback, useMemo, useState } from 'react';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { ColumnDef } from '@tanstack/react-table';
import { AlertCircle, Plus, RefreshCw, RotateCcw, Save, Trash2 } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { FungsionalBesaranForm } from '@/components/besaran/FungsionalBesaranForm';
import { PelaksanaBesaranForm } from '@/components/besaran/PelaksanaBesaranForm';
import { StrukturalBesaranForm } from '@/components/besaran/StrukturalBesaranForm';
import { ImportPanel } from '@/components/master/ImportPanel';
import { MoneyInput } from '@/components/besaran/MoneyInput';
import {
  CompactDataGrid,
  DockedToolbar,
  DockedToolbarButton,
  DockedToolbarDivider,
  LedgerPanel,
} from '@/components/ledger';
import { Badge } from '@/components/ui/Badge';
import { DestructiveConfirmModal } from '@/components/ui/DestructiveConfirmModal';
import { SkeletonTable } from '@/components/ui/SkeletonTable';
import { useAuth } from '@/context/AuthContext';
import { useToast } from '@/context/ToastContext';
import { api, ApiError, buildQueryString } from '@/lib/api';
import {
  BESARAN_TEMPLATE_FILENAME,
  buildBulkPayload,
  computeTotalsWithDrafts,
  draftFromRow,
  effectiveNominal,
  formatMoney,
  getCurrentPeriod,
  JENIS_JABATAN_LABEL,
} from '@/lib/tppBesaran';
import { cn } from '@/lib/utils';
import {
  JENIS_JABATAN_TABS,
  NOMINAL_FIELDS,
  type JenisJabatan,
  type NominalField,
  type PaginatedResponse,
  type TppBesaran,
  type TppBesaranBulkItem,
  type TppBesaranBulkResponse,
  type TppBesaranDraft,
  type TppBesaranPayload,
  type TppBesaranSummaryRow,
} from '@/types/tpp-besaran';

const WRITE_ROLES = new Set(['super_admin', 'admin_utama', 'admin_kota']);

/**
 * Form Master Besaran TPP bulanan.
 * Tiga tab jenis jabatan (Struktural/Fungsional/Pelaksana), nominal
 * dapat diedit langsung di grid lalu disimpan massal (bulk upsert).
 */
export function MasterBesaranTppPage() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const canWrite = user ? WRITE_ROLES.has(user.role) : false;

  const [periode, setPeriode] = useState(getCurrentPeriod);
  const [activeTab, setActiveTab] = useState<JenisJabatan>('STRUKTURAL');
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [drafts, setDrafts] = useState<Map<number, TppBesaranDraft>>(new Map());
  const [createOpen, setCreateOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<TppBesaran | null>(null);

  // ------------------------------------------------------------------
  // Queries
  // ------------------------------------------------------------------
  const listQuery = useQuery({
    queryKey: ['tpp-besaran', periode, activeTab, search, page, pageSize],
    queryFn: () =>
      api.get<PaginatedResponse<TppBesaran>>(
        `/masters/tpp-besaran${buildQueryString({
          periode,
          jenis_jabatan: activeTab,
          search,
          page,
          page_size: pageSize,
        })}`,
      ),
    placeholderData: (previousData) => previousData,
  });

  const summaryQuery = useQuery({
    queryKey: ['tpp-besaran-summary', periode],
    queryFn: () =>
      api.get<TppBesaranSummaryRow[]>(
        `/masters/tpp-besaran/summary${buildQueryString({ periode })}`,
      ),
  });

  const rows = useMemo(() => listQuery.data?.items ?? [], [listQuery.data]);
  const meta = listQuery.data?.meta;
  const startIndex = ((meta?.page ?? 1) - 1) * (meta?.page_size ?? pageSize);

  // ------------------------------------------------------------------
  // Mutations
  // ------------------------------------------------------------------
  const invalidateAll = useCallback(() => {
    void queryClient.invalidateQueries({ queryKey: ['tpp-besaran'] });
    void queryClient.invalidateQueries({ queryKey: ['tpp-besaran-summary'] });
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

  const bulkMutation = useMutation({
    mutationFn: (items: TppBesaranBulkItem[]) =>
      api.patch<TppBesaranBulkResponse>('/masters/tpp-besaran/bulk', { items }),
    onSuccess: (data) => {
      setDrafts(new Map());
      invalidateAll();
      toast({
        variant: 'success',
        title: t('besaran.saved', { count: data.created + data.updated }),
      });
    },
    onError: handleError,
  });

  const createMutation = useMutation({
    mutationFn: (payload: TppBesaranPayload) =>
      api.post<TppBesaran>('/masters/tpp-besaran', payload),
    onSuccess: () => {
      setCreateOpen(false);
      invalidateAll();
      toast({ variant: 'success', title: t('besaran.created') });
    },
    onError: handleError,
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => api.delete<void>(`/masters/tpp-besaran/${id}`),
    onSuccess: () => {
      setDeleteTarget(null);
      setDrafts(new Map());
      invalidateAll();
      toast({ variant: 'success', title: t('besaran.deleted') });
    },
    onError: handleError,
  });

  // ------------------------------------------------------------------
  // Handlers
  // ------------------------------------------------------------------
  const changeTab = (jenis: JenisJabatan) => {
    setActiveTab(jenis);
    setPage(1);
    setDrafts(new Map());
  };

  const handleNominalChange = useCallback(
    (row: TppBesaran, field: NominalField, value: number) => {
      setDrafts((previous) => {
        const next = new Map(previous);
        const current = next.get(row.id) ?? draftFromRow(row);
        next.set(row.id, { ...current, [field]: value });

        return next;
      });
    },
    [],
  );

  const handleSave = () => {
    const items = buildBulkPayload(rows, drafts);

    if (items.length === 0) {
      return;
    }

    bulkMutation.mutate(buildBulkPayload(rows, drafts));
  };

  const rowTotal = useCallback(
    (row: TppBesaran) =>
      NOMINAL_FIELDS.reduce(
        (sum, field) => sum + effectiveNominal(row, field, drafts.get(row.id)),
        0,
      ),
    [drafts],
  );

  const totals = useMemo(() => computeTotalsWithDrafts(rows, drafts), [rows, drafts]);
  const totalReguler =
    totals.beban_kerja +
    totals.prestasi_kerja +
    totals.kondisi_kerja +
    totals.kelangkaan_profesi;
  const totalTambahan =
    totals.tambahan_beban_kerja +
    totals.tambahan_prestasi_kerja +
    totals.tambahan_kondisi_kerja +
    totals.tambahan_kelangkaan_profesi;

  // ------------------------------------------------------------------
  // Kolom grid
  // ------------------------------------------------------------------
  const columns = useMemo<ColumnDef<TppBesaran>[]>(() => {
    const identityColumns: ColumnDef<TppBesaran>[] = [
      {
        id: 'no',
        header: () => t('besaran.columns.no'),
        size: 46,
        cell: ({ row }) => (
          <span className="font-mono-num text-content-muted">{startIndex + row.index + 1}</span>
        ),
      },
      {
        id: 'induk_id',
        header: () => t('besaran.columns.indukId'),
        size: 110,
        cell: ({ row }) => (
          <span className="font-mono-num font-medium">{row.original.induk_id}</span>
        ),
      },
      {
        id: 'unit_id',
        header: () => t('besaran.columns.unitId'),
        size: 130,
        cell: ({ row }) => <span className="font-mono-num">{row.original.unit_id}</span>,
      },
    ];

    if (activeTab !== 'STRUKTURAL') {
      identityColumns.push({
        id: 'jabatan_id',
        header: () => t('besaran.columns.jabatanId'),
        size: 150,
        cell: ({ row }) => <span className="font-mono-num">{row.original.jabatan_id}</span>,
      });
    }

    identityColumns.push(
      {
        id: 'nama_unit',
        header: () => t('besaran.columns.namaUnit'),
        size: 220,
        cell: ({ row }) => (
          <span className="truncate text-content-secondary">{row.original.nama_unit ?? '—'}</span>
        ),
      },
      {
        id: 'nama_jabatan',
        header: () => t('besaran.columns.namaJabatan'),
        size: 240,
        cell: ({ row }) => (
          <span className="truncate text-content-primary">
            {row.original.nama_jabatan ?? '—'}
          </span>
        ),
      },
    );

    return [
      ...identityColumns,
      ...NOMINAL_FIELDS.map<ColumnDef<TppBesaran>>((field) => ({
        id: field,
        header: () => t(`besaran.columns.${field}`),
        size: 132,
        enableSorting: false,
        cell: ({ row }) => (
          <MoneyInput
            value={effectiveNominal(row.original, field, drafts.get(row.original.id))}
            onChange={(value) => handleNominalChange(row.original, field, value)}
            disabled={!canWrite}
            ariaLabel={`${t(`besaran.columns.${field}`)} ${row.original.nama_jabatan ?? row.original.jabatan_id}`}
          />
        ),
      })),
      {
        id: 'total',
        header: () => t('besaran.columns.total'),
        size: 140,
        enableSorting: false,
        cell: ({ row }) => (
          <span className="font-mono-num font-semibold text-content-primary">
            {formatMoney(rowTotal(row.original))}
          </span>
        ),
      },
      {
        id: 'aksi',
        header: () => <span className="sr-only">{t('besaran.columns.aksi')}</span>,
        size: 50,
        enableSorting: false,
        cell: ({ row }) =>
          canWrite ? (
            <button
              type="button"
              onClick={() => setDeleteTarget(row.original)}
              className="btn-icon h-6 w-6"
              style={{ color: 'var(--color-danger-solid)' }}
              aria-label={t('besaran.delete')}
              title={t('besaran.delete')}
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          ) : null,
      },
    ];
  }, [activeTab, canWrite, drafts, handleNominalChange, rowTotal, startIndex, t]);

  const activeSummary = summaryQuery.data?.find((row) => row.jenis_jabatan === activeTab);

  return (
    <div className="space-y-3">
      {/* Header halaman */}
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="text-page-title text-content-primary">{t('besaran.title')}</h1>
          <p className="mt-0.5 max-w-3xl text-[12px] leading-relaxed text-content-secondary">
            {t('besaran.description')}
          </p>
        </div>

        <div className="flex items-end gap-2">
          <label className="block">
            <span className="label">{t('besaran.periode')}</span>
            <input
              type="month"
              value={periode}
              onChange={(event) => {
                setPeriode(event.target.value);
                setPage(1);
                setDrafts(new Map());
              }}
              className="input h-[30px] w-[150px] font-mono-num"
              aria-label={t('besaran.periode')}
            />
          </label>

          <Badge variant={canWrite ? 'accent' : 'neutral'}>
            {canWrite ? t('besaran.readWrite') : t('besaran.readOnly')}
          </Badge>
        </div>
      </div>

      {/* Tabs jenis jabatan */}
      <div className="flex flex-wrap items-center gap-1 border-b border-rule" role="tablist">
        {JENIS_JABATAN_TABS.map((jenis) => {
          const count =
            summaryQuery.data?.find((row) => row.jenis_jabatan === jenis)?.jumlah ?? 0;
          const isActive = jenis === activeTab;

          return (
            <button
              key={jenis}
              type="button"
              role="tab"
              aria-selected={isActive}
              onClick={() => changeTab(jenis)}
              className={cn(
                '-mb-px flex items-center gap-1.5 border-b-2 px-2.5 py-1.5 text-[12px] font-medium transition-colors duration-[120ms]',
                isActive
                  ? 'border-accent text-accent'
                  : 'border-transparent text-content-muted hover:text-content-primary',
              )}
            >
              {JENIS_JABATAN_LABEL[jenis]}
              <span className="font-mono-num text-[11px] text-content-muted">({count})</span>
            </button>
          );
        })}
      </div>

      {/* Panel grid */}
      <LedgerPanel
        title={t('besaran.panelTitle', { jenis: JENIS_JABATAN_LABEL[activeTab] })}
        description={periode}
        bodyClassName="p-0"
        actions={
          activeSummary ? (
            <Badge variant="info">
              {t('besaran.summary.grandTotal')}: Rp {formatMoney(activeSummary.grand_total)}
            </Badge>
          ) : null
        }
      >
        <DockedToolbar
          search={{
            value: search,
            onChange: (value) => {
              setSearch(value);
              setPage(1);
            },
            placeholder: t('besaran.searchPlaceholder'),
          }}
          trailing={
            drafts.size > 0 ? (
              <Badge variant="warning">{t('besaran.dirty', { count: drafts.size })}</Badge>
            ) : null
          }
        >
          {canWrite ? (
            <>
              <DockedToolbarButton
                icon={Plus}
                variant="primary"
                onClick={() => setCreateOpen(true)}
              >
                {t('besaran.add')}
              </DockedToolbarButton>
              <DockedToolbarDivider />
            </>
          ) : null}

          <DockedToolbarButton
            icon={Save}
            onClick={handleSave}
            disabled={!canWrite || drafts.size === 0 || bulkMutation.isPending}
          >
            {t('besaran.save')}
          </DockedToolbarButton>

          <DockedToolbarButton
            icon={RotateCcw}
            onClick={() => setDrafts(new Map())}
            disabled={drafts.size === 0 || bulkMutation.isPending}
          >
            {t('besaran.discard')}
          </DockedToolbarButton>

          <DockedToolbarDivider />

          <DockedToolbarButton
            icon={RefreshCw}
            onClick={() => {
              void listQuery.refetch();
              void summaryQuery.refetch();
            }}
            disabled={listQuery.isFetching}
          >
            {t('besaran.refresh')}
          </DockedToolbarButton>
        </DockedToolbar>

        {listQuery.isLoading ? (
          <div className="p-3">
            <SkeletonTable rows={6} columns={8} />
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
                : t('besaran.loadError')}
            </p>
            <button type="button" className="btn" onClick={() => void listQuery.refetch()}>
              {t('besaran.refresh')}
            </button>
          </div>
        ) : (
          <CompactDataGrid<TppBesaran>
            data={rows}
            columns={columns}
            frozenColumns={activeTab === 'STRUKTURAL' ? 5 : 6}
            getRowId={(row) => String(row.id)}
            emptyMessage={t('besaran.empty')}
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
            footer={
              <div className="flex flex-wrap items-center gap-x-6 gap-y-1">
                <span className="text-grid-header uppercase text-content-secondary">
                  {t('grid.total')}
                </span>
                <span className="font-mono-num">
                  {t('besaran.summary.reguler')}: {formatMoney(totalReguler)}
                </span>
                <span className="font-mono-num">
                  {t('besaran.summary.tambahan')}: {formatMoney(totalTambahan)}
                </span>
                <span className="font-mono-num font-bold" style={{ color: 'var(--accent-primary)' }}>
                  {t('besaran.summary.grandTotal')}: Rp {formatMoney(totals.grandTotal)}
                </span>
              </div>
            }
          />
        )}
      </LedgerPanel>

      <ImportPanel
        key={activeTab}
        label={t('besaran.importTitle', { jenis: JENIS_JABATAN_LABEL[activeTab] })}
        description={t('besaran.importDescription', { jenis: JENIS_JABATAN_LABEL[activeTab] })}
        templatePath={`/masters/tpp-besaran/template?jenis=${activeTab}`}
        importPath={`/masters/tpp-besaran/import?jenis=${activeTab}`}
        templateFilename={BESARAN_TEMPLATE_FILENAME[activeTab]}
        accept=".xlsx,.xls,.csv"
        onImported={() => {
          void queryClient.invalidateQueries({ queryKey: ['tpp-besaran'] });
          void queryClient.invalidateQueries({ queryKey: ['tpp-besaran-summary'] });
          void queryClient.invalidateQueries({ queryKey: ['master-units'] });
        }}
      />

      {/* Modal tambah — form terpisah per jenis jabatan */}
      {activeTab === 'STRUKTURAL' ? (
        <StrukturalBesaranForm
          open={createOpen}
          onClose={() => setCreateOpen(false)}
          periode={periode}
          isSaving={createMutation.isPending}
          onSubmit={(payload) => createMutation.mutate(payload)}
        />
      ) : activeTab === 'FUNGSIONAL' ? (
        <FungsionalBesaranForm
          open={createOpen}
          onClose={() => setCreateOpen(false)}
          periode={periode}
          isSaving={createMutation.isPending}
          onSubmit={(payload) => createMutation.mutate(payload)}
        />
      ) : (
        <PelaksanaBesaranForm
          open={createOpen}
          onClose={() => setCreateOpen(false)}
          periode={periode}
          isSaving={createMutation.isPending}
          onSubmit={(payload) => createMutation.mutate(payload)}
        />
      )}

      {/* Konfirmasi hapus */}
      <DestructiveConfirmModal
        open={deleteTarget !== null}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => {
          if (deleteTarget) {
            deleteMutation.mutate(deleteTarget.id);
          }
        }}
        title={t('besaran.deleteTitle')}
        message={t('besaran.deleteMessage', {
          key: deleteTarget
            ? `${deleteTarget.induk_id}/${deleteTarget.unit_id}/${deleteTarget.jabatan_id}`
            : '',
        })}
        isLoading={deleteMutation.isPending}
      />
    </div>
  );
}
