import { useEffect, useMemo, useState } from 'react';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { ColumnDef } from '@tanstack/react-table';
import {
  AlertCircle,
  ArrowLeft,
  Calculator,
  FileDown,
  FileText,
  Lock,
  LockOpen,
  RefreshCw,
  Save,
} from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { Link, useParams } from 'react-router-dom';

import { MoneyInput } from '@/components/besaran/MoneyInput';
import {
  CompactDataGrid,
  DockedToolbar,
  DockedToolbarButton,
  DockedToolbarDivider,
  LedgerPanel,
} from '@/components/ledger';
import { Badge } from '@/components/ui/Badge';
import { SkeletonTable } from '@/components/ui/SkeletonTable';
import { useAuth } from '@/context/AuthContext';
import { useToast } from '@/context/ToastContext';
import { api, ApiError, buildQueryString } from '@/lib/api';
import { downloadFile } from '@/lib/download';
import {
  buildDetailPayload,
  draftChanged,
  draftFromDetail,
  sumDetail,
  toNumber,
} from '@/lib/pengajuan';
import { formatMoney } from '@/lib/tppBesaran';
import type {
  CalculatePengajuanResponse,
  DetailInputDraft,
  LampiranCode,
  PengajuanDetailPage,
  PengajuanDetailRow,
} from '@/types/pengajuan';

const WRITE_ROLES = new Set(['super_admin', 'admin_utama', 'admin_kota', 'admin_opd']);
const FORCE_ROLES = new Set(['super_admin', 'admin_utama']);
const LAMPIRAN: LampiranCode[] = ['B1', 'B2', 'B3', 'B4', 'B5', 'B6'];

interface CountInputProps {
  value: number;
  onChange: (value: number) => void;
  disabled: boolean;
  label: string;
  max?: number;
}

function CountInput({ value, onChange, disabled, label, max = 31 }: CountInputProps) {
  return (
    <input
      type="number"
      min={0}
      max={max}
      value={value}
      disabled={disabled}
      aria-label={label}
      onChange={(event) => {
        const parsed = Number(event.target.value);

        onChange(Number.isFinite(parsed) ? Math.max(0, Math.min(max, Math.trunc(parsed))) : 0);
      }}
      className="h-6 w-[44px] rounded-sm border border-rule bg-surface px-1 text-center font-mono-num text-[11px] outline-none focus:border-accent disabled:cursor-not-allowed disabled:bg-surface-alt/60 disabled:text-content-muted"
    />
  );
}

/**
 * Detail pengajuan TPP (Admin OPD / Admin).
 * Grid inline edit TL1–TMK, kehadiran, jaspel, zakat + Proses Hitung
 * + cetak Lampiran F4 & export bank.
 */
export function PengajuanDetailPage() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const params = useParams<{ masterId: string }>();
  const masterId = Number(params.masterId ?? 0);

  const canWrite = user ? WRITE_ROLES.has(user.role) : false;
  const canForce = user ? FORCE_ROLES.has(user.role) : false;

  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [search, setSearch] = useState('');
  const [drafts, setDrafts] = useState<Map<number, DetailInputDraft>>(new Map());
  const [lampiran, setLampiran] = useState<LampiranCode>('B1');
  const [downloading, setDownloading] = useState(false);

  const detailQuery = useQuery({
    queryKey: ['pengajuan-detail', masterId, page, pageSize, search],
    queryFn: () =>
      api.get<PengajuanDetailPage>(
        `/pengajuan/${masterId}/details${buildQueryString({ page, page_size: pageSize, search })}`,
      ),
    enabled: Number.isFinite(masterId) && masterId > 0,
    placeholderData: (previousData) => previousData,
  });

  const master = detailQuery.data?.master;
  const items = useMemo(() => detailQuery.data?.items ?? [], [detailQuery.data]);
  const locked = master?.status_lock ?? false;

  useEffect(() => {
    setDrafts(new Map());
  }, [masterId, page, pageSize, search]);

  const dirtyCount = useMemo(
    () =>
      items.filter((detail) => {
        const draft = drafts.get(detail.id);

        return draft !== undefined && draftChanged(detail, draft);
      }).length,
    [drafts, items],
  );

  const totals = useMemo(
    () => ({
      bruto: sumDetail(items, 'tpp_diperhitungkan'),
      pph21: sumDetail(items, 'pph21_tpp'),
      diterima: sumDetail(items, 'tpp_diterima'),
    }),
    [items],
  );

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ['pengajuan-detail'] });
    void queryClient.invalidateQueries({ queryKey: ['pengajuan-list'] });
  };

  const handleError = (error: unknown) => {
    if (error instanceof ApiError && error.status === 409 && canForce) {
      toast({
        variant: 'warning',
        title: t('toast.warning'),
        description: `${error.message} ${t('pengajuan.forceHint')}`,
      });

      return;
    }

    toast({
      variant: 'error',
      title: t('toast.error'),
      description: error instanceof ApiError ? error.message : String(error),
    });
  };

  const saveMutation = useMutation({
    mutationFn: (payload: ReturnType<typeof buildDetailPayload>) =>
      api.put<{ updated: number; total: number }>(`/pengajuan/${masterId}/details`, {
        items: payload,
      }),
    onSuccess: (result) => {
      setDrafts(new Map());
      invalidate();
      toast({ variant: 'success', title: t('pengajuan.saved', { count: result.updated }) });
    },
    onError: handleError,
  });

  const calculateMutation = useMutation({
    mutationFn: (force: boolean) =>
      api.post<CalculatePengajuanResponse>(`/pengajuan/${masterId}/calculate`, {
        force_unclosed_prior_periods: force,
      }),
    onSuccess: (result) => {
      invalidate();
      toast({
        variant: 'success',
        title: t('pengajuan.calculated', { count: result.processed }),
        description:
          result.prior_period_warnings.length > 0
            ? result.prior_period_warnings.join(' · ')
            : undefined,
      });
    },
    onError: handleError,
  });

  const lockMutation = useMutation({
    mutationFn: (nextLocked: boolean) =>
      api.patch(`/pengajuan/${masterId}/lock`, { status_lock: nextLocked, reason: null }),
    onSuccess: () => {
      invalidate();
      toast({ variant: 'success', title: t('pengajuan.lockUpdated') });
    },
    onError: handleError,
  });

  const handleDownload = async (path: string, fallback: string) => {
    setDownloading(true);

    try {
      await downloadFile(path, fallback);
      toast({ variant: 'success', title: t('pengajuan.downloaded') });
    } catch (error) {
      handleError(error);
    } finally {
      setDownloading(false);
    }
  };

  const handleSave = () => {
    const payload = buildDetailPayload(items, drafts);

    if (payload.length === 0) {
      return;
    }

    saveMutation.mutate(payload);
  };

  const changeDraft = (
    detail: PengajuanDetailRow,
    field: keyof DetailInputDraft,
    value: number | null,
  ) => {
    setDrafts((previous) => {
      const next = new Map(previous);
      const current = next.get(detail.id) ?? draftFromDetail(detail);
      next.set(detail.id, { ...current, [field]: value });

      return next;
    });
  };

  const effective = <K extends keyof DetailInputDraft>(
    detail: PengajuanDetailRow,
    field: K,
  ): DetailInputDraft[K] => {
    const draft = drafts.get(detail.id);

    return draft ? draft[field] : draftFromDetail(detail)[field];
  };

  const columns = useMemo<ColumnDef<PengajuanDetailRow>[]>(() => {
    const inputCell = (
      detail: PengajuanDetailRow,
      field: keyof DetailInputDraft,
      label: string,
      max = 31,
    ) => (
      <CountInput
        value={Number(effective(detail, field) ?? 0)}
        onChange={(value) => changeDraft(detail, field, value)}
        disabled={!canWrite || locked}
        label={`${label} ${detail.nip}`}
        max={max}
      />
    );

    return [
      {
        id: 'no',
        header: () => t('pengajuan.columnsDetail.no'),
        size: 42,
        cell: ({ row }) => (
          <span className="font-mono-num text-content-muted">
            {(detailQuery.data?.page ?? 1) * 0 + row.index + 1}
          </span>
        ),
      },
      {
        id: 'nip',
        header: () => t('pengajuan.columnsDetail.nip'),
        size: 190,
        cell: ({ row }) => (
          <span className="font-mono-num text-[11.5px]">{row.original.nip}</span>
        ),
      },
      {
        id: 'nama',
        header: () => t('pengajuan.columnsDetail.nama'),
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
      ...(['tl1', 'tl2', 'tl3', 'tl4', 'psw1', 'psw2', 'psw3', 'psw4', 'tmk'] as const).map<
        ColumnDef<PengajuanDetailRow>
      >((field) => ({
        id: field,
        header: () => t(`pengajuan.columnsDetail.${field}`),
        size: 58,
        enableSorting: false,
        cell: ({ row }) =>
          inputCell(
            row.original,
            field,
            t(`pengajuan.columnsDetail.${field}`),
            field === 'tmk' ? 31 : 10,
          ),
      })),
      {
        id: 'hari_kerja',
        header: () => t('pengajuan.columnsDetail.hari_kerja'),
        size: 74,
        enableSorting: false,
        cell: ({ row }) =>
          inputCell(row.original, 'hari_kerja', t('pengajuan.columnsDetail.hari_kerja'), 31),
      },
      {
        id: 'hari_hadir',
        header: () => t('pengajuan.columnsDetail.hari_hadir'),
        size: 74,
        enableSorting: false,
        cell: ({ row }) =>
          inputCell(row.original, 'hari_hadir', t('pengajuan.columnsDetail.hari_hadir'), 31),
      },
      {
        id: 'kehadiran',
        header: () => t('pengajuan.columnsDetail.kehadiran'),
        size: 96,
        enableSorting: false,
        cell: ({ row }) => (
          <CountInput
            value={Number(effective(row.original, 'persentase_kehadiran') ?? 0)}
            onChange={(value) => changeDraft(row.original, 'persentase_kehadiran', value)}
            disabled={!canWrite || locked}
            label={t('pengajuan.columnsDetail.kehadiran')}
            max={100}
          />
        ),
      },
      {
        id: 'jasa_pelayanan',
        header: () => t('pengajuan.columnsDetail.jasa_pelayanan'),
        size: 132,
        enableSorting: false,
        cell: ({ row }) => (
          <MoneyInput
            value={Number(effective(row.original, 'jasa_pelayanan') ?? 0)}
            onChange={(value) => changeDraft(row.original, 'jasa_pelayanan', value)}
            disabled={!canWrite || locked}
            ariaLabel={t('pengajuan.columnsDetail.jasa_pelayanan')}
          />
        ),
      },
      {
        id: 'zakat',
        header: () => t('pengajuan.columnsDetail.zakat'),
        size: 120,
        enableSorting: false,
        cell: ({ row }) => (
          <MoneyInput
            value={Number(effective(row.original, 'zakat') ?? 0)}
            onChange={(value) => changeDraft(row.original, 'zakat', value)}
            disabled={!canWrite || locked}
            ariaLabel={t('pengajuan.columnsDetail.zakat')}
          />
        ),
      },
      {
        id: 'prk',
        header: () => t('pengajuan.columnsDetail.prk'),
        size: 66,
        cell: ({ row }) => (
          <span className="font-mono-num">{toNumber(row.original.prk_persen).toFixed(2)}</span>
        ),
      },
      {
        id: 'dk',
        header: () => t('pengajuan.columnsDetail.dk'),
        size: 66,
        cell: ({ row }) => (
          <span className="font-mono-num">{toNumber(row.original.dk_persen).toFixed(2)}</span>
        ),
      },
      {
        id: 'bruto',
        header: () => t('pengajuan.columnsDetail.bruto'),
        size: 128,
        cell: ({ row }) => (
          <span className="font-mono-num">
            {formatMoney(row.original.tpp_diperhitungkan)}
          </span>
        ),
      },
      {
        id: 'pph21',
        header: () => t('pengajuan.columnsDetail.pph21'),
        size: 118,
        cell: ({ row }) => (
          <span className="inline-flex items-center gap-1">
            <span className="font-mono-num">{formatMoney(row.original.pph21_tpp)}</span>
            {toNumber(row.original.pph21_kelebihan_bayar) > 0 ? (
              <Badge variant="warning">{t('pengajuan.kelebihan')}</Badge>
            ) : null}
          </span>
        ),
      },
      {
        id: 'bpjs',
        header: () => t('pengajuan.columnsDetail.bpjs'),
        size: 104,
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
        header: () => t('pengajuan.columnsDetail.diterima'),
        size: 128,
        cell: ({ row }) => (
          <span className="font-mono-num font-semibold text-accent">
            {formatMoney(row.original.tpp_diterima)}
          </span>
        ),
      },
    ];
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [canWrite, drafts, locked, t]);

  if (!Number.isFinite(masterId) || masterId <= 0) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center">
        <p className="text-[12.5px] text-content-secondary">{t('pengajuan.loadError')}</p>
      </div>
    );
  }

  if (detailQuery.isLoading) {
    return (
      <div className="space-y-3">
        <div className="skeleton h-20 rounded-md" />
        <SkeletonTable rows={8} columns={10} />
      </div>
    );
  }

  if (detailQuery.isError || !master) {
    return (
      <div className="flex min-h-[50vh] flex-col items-center justify-center gap-3 text-center">
        <AlertCircle className="h-7 w-7" style={{ color: 'var(--color-danger)' }} aria-hidden="true" />
        <p className="max-w-md text-[12.5px] text-content-secondary">
          {detailQuery.error instanceof ApiError
            ? detailQuery.error.message
            : t('pengajuan.loadError')}
        </p>
        <Link to="/proses/pengajuan" className="btn">
          {t('pengajuan.back')}
        </Link>
      </div>
    );
  }

  const totalRows = detailQuery.data?.total ?? 0;

  return (
    <div className="space-y-3">
      {/* Header pengajuan */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Link to="/proses/pengajuan" className="btn-icon" aria-label={t('pengajuan.back')}>
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          </Link>
          <div>
            <h1 className="text-page-title text-content-primary">{t('pengajuan.detailTitle')}</h1>
            <p className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[12px] text-content-secondary">
              <span className="font-mono-num font-medium">{master.unit_id}</span>
              <span>·</span>
              <span className="font-mono-num">{master.periode}</span>
              <Badge variant="neutral">
                Batch #{master.batch_no} ({master.jenis_pengajuan})
              </Badge>
              {locked ? (
                <Badge variant="success" icon={<Lock className="h-3 w-3" aria-hidden="true" />}>
                  {t('pengajuan.statusLocked')}
                </Badge>
              ) : (
                <Badge variant="warning">{t('pengajuan.statusDraft')}</Badge>
              )}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <Badge variant="info">
            {t('pengajuan.columns.detail')}: <span className="font-mono-num">{totalRows}</span>
          </Badge>
          <Badge variant="neutral">
            {t('pengajuan.columns.bruto')}: Rp {formatMoney(totals.bruto)}
          </Badge>
          <Badge variant="neutral">
            {t('pengajuan.columns.pph21')}: Rp {formatMoney(totals.pph21)}
          </Badge>
          <Badge variant="accent">
            {t('pengajuan.columns.diterima')}: Rp {formatMoney(totals.diterima)}
          </Badge>
        </div>
      </div>

      {locked ? (
        <p className="rounded-sm border border-warning bg-warning-bg px-2.5 py-1.5 text-[11.5px] text-warning">
          {t('pengajuan.lockedNotice')}
        </p>
      ) : null}

      <LedgerPanel
        title={t('pengajuan.detailPanelTitle')}
        description={t('pengajuan.detailPanelDescription')}
        actions={
          dirtyCount > 0 ? (
            <Badge variant="warning">{t('pengajuan.dirty', { count: dirtyCount })}</Badge>
          ) : null
        }
        bodyClassName="p-0"
      >
        <DockedToolbar
          search={{
            value: search,
            onChange: (value) => {
              setSearch(value);
              setPage(1);
            },
            placeholder: t('pengajuan.searchDetail'),
          }}
        >
          <DockedToolbarButton
            icon={Save}
            variant="primary"
            onClick={handleSave}
            disabled={!canWrite || locked || dirtyCount === 0 || saveMutation.isPending}
          >
            {t('pengajuan.saveInput')}
          </DockedToolbarButton>

          <DockedToolbarButton
            icon={Calculator}
            onClick={() => calculateMutation.mutate(false)}
            disabled={!canWrite || locked || calculateMutation.isPending}
          >
            {t('pengajuan.process')}
          </DockedToolbarButton>

          {canForce ? (
            <DockedToolbarButton
              icon={Calculator}
              onClick={() => calculateMutation.mutate(true)}
              disabled={!canWrite || locked || calculateMutation.isPending}
              title={t('pengajuan.forceHint')}
            >
              {t('pengajuan.forceProcess')}
            </DockedToolbarButton>
          ) : null}

          <DockedToolbarDivider />

          <div className="flex items-center gap-1">
            <select
              value={lampiran}
              onChange={(event) => setLampiran(event.target.value as LampiranCode)}
              className="input h-[30px] w-[92px] cursor-pointer text-[11.5px]"
              aria-label={t('pengajuan.lampiran')}
            >
              {LAMPIRAN.map((code) => (
                <option key={code} value={code}>
                  {code}
                </option>
              ))}
            </select>
            <DockedToolbarButton
              icon={FileText}
              onClick={() =>
                void handleDownload(
                  `/pengajuan/${masterId}/export/pdf?lampiran=${lampiran}&format=pdf`,
                  `Lampiran-${lampiran}.pdf`,
                )
              }
              disabled={downloading}
            >
              {t('pengajuan.print')}
            </DockedToolbarButton>
          </div>

          <DockedToolbarButton
            icon={FileDown}
            onClick={() =>
              void handleDownload(
                `/pengajuan/${masterId}/export/bank-xlsx`,
                'Pemindahbukuan-Bank.xlsx',
              )
            }
            disabled={downloading}
          >
            {t('pengajuan.exportBank')}
          </DockedToolbarButton>

          <DockedToolbarDivider />

          <DockedToolbarButton
            icon={locked ? LockOpen : Lock}
            onClick={() => lockMutation.mutate(!locked)}
            disabled={!canWrite || lockMutation.isPending}
          >
            {locked ? t('pengajuan.unlock') : t('pengajuan.lock')}
          </DockedToolbarButton>

          <DockedToolbarButton icon={RefreshCw} onClick={() => void detailQuery.refetch()}>
            {t('pengajuan.refresh')}
          </DockedToolbarButton>
        </DockedToolbar>

        <CompactDataGrid<PengajuanDetailRow>
          data={items}
          columns={columns}
          frozenColumns={3}
          getRowId={(row) => String(row.id)}
          emptyMessage={t('pengajuan.emptyDetail')}
          manualPagination={{
            pageIndex: (detailQuery.data?.page ?? 1) - 1,
            pageSize: detailQuery.data?.page_size ?? pageSize,
            pageCount: Math.max(1, Math.ceil(totalRows / (detailQuery.data?.page_size ?? pageSize))),
            totalRows,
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
                {t('pengajuan.columns.bruto')}: {formatMoney(totals.bruto)}
              </span>
              <span className="font-mono-num">
                {t('pengajuan.columns.pph21')}: {formatMoney(totals.pph21)}
              </span>
              <span className="font-mono-num" style={{ color: 'var(--accent-primary)' }}>
                {t('pengajuan.columns.diterima')}: {formatMoney(totals.diterima)}
              </span>
            </div>
          }
        />
      </LedgerPanel>
    </div>
  );
}
