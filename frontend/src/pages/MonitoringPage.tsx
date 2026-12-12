import { useMemo, useState } from 'react';

import { useQuery } from '@tanstack/react-query';
import type { ColumnDef } from '@tanstack/react-table';
import { AlertCircle, FileDown, FileText, RefreshCw } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import {
  CompactDataGrid,
  DockedToolbar,
  DockedToolbarButton,
  LedgerPanel,
} from '@/components/ledger';
import { Badge } from '@/components/ui/Badge';
import { SkeletonTable } from '@/components/ui/SkeletonTable';
import { useToast } from '@/context/ToastContext';
import { api, buildQueryString } from '@/lib/api';
import { downloadFile } from '@/lib/download';
import { formatMoney, getCurrentPeriod } from '@/lib/tppBesaran';
import { cn } from '@/lib/utils';
import type {
  MonitoringBpjsRow,
  MonitoringPph21Row,
  MonitoringTppRow,
  MonitoringTab,
} from '@/types/monitoring';

const TABS: Array<{ key: MonitoringTab; labelKey: string }> = [
  { key: 'tpp', labelKey: 'monitoring.tabs.tpp' },
  { key: 'pph21', labelKey: 'monitoring.tabs.pph21' },
  { key: 'bpjs', labelKey: 'monitoring.tabs.bpjs' },
];

function toAmount(value: string | number | undefined): number {
  return Number(value ?? 0);
}

/**
 * Monitoring realisasi TPP, PPh 21, dan BPJS per OPD (`prd.md` §5.4).
 * Termasuk export TPP Bruto & Disiplin Kinerja.
 */
export function MonitoringPage() {
  const { t } = useTranslation();
  const { toast } = useToast();

  const [periode, setPeriode] = useState(getCurrentPeriod);
  const [unitId, setUnitId] = useState('');
  const [tab, setTab] = useState<MonitoringTab>('tpp');
  const [downloading, setDownloading] = useState(false);

  const scope = buildQueryString({ periode, unit_id: unitId.trim().toUpperCase() });

  const tppQuery = useQuery({
    queryKey: ['monitoring-tpp', periode, unitId],
    queryFn: () => api.get<MonitoringTppRow[]>(`/monitoring/tpp${scope}`),
  });
  const pphQuery = useQuery({
    queryKey: ['monitoring-pph21', periode, unitId],
    queryFn: () => api.get<MonitoringPph21Row[]>(`/monitoring/pph21${scope}`),
  });
  const bpjsQuery = useQuery({
    queryKey: ['monitoring-bpjs', periode, unitId],
    queryFn: () => api.get<MonitoringBpjsRow[]>(`/monitoring/bpjs${scope}`),
  });

  const tppRows = useMemo(() => tppQuery.data ?? [], [tppQuery.data]);
  const pphRows = useMemo(() => pphQuery.data ?? [], [pphQuery.data]);
  const bpjsRows = useMemo(() => bpjsQuery.data ?? [], [bpjsQuery.data]);

  const totals = useMemo(() => {
    if (tab === 'tpp') {
      return {
        asn: tppRows.reduce((sum, row) => sum + row.jumlah_asn, 0),
        primary: tppRows.reduce((sum, row) => sum + toAmount(row.tpp_bruto), 0),
        secondary: tppRows.reduce((sum, row) => sum + toAmount(row.tpp_diterima), 0),
      };
    }

    if (tab === 'pph21') {
      return {
        asn: pphRows.reduce((sum, row) => sum + row.jumlah_asn, 0),
        primary: pphRows.reduce((sum, row) => sum + toAmount(row.total_pph21), 0),
        secondary: pphRows.reduce(
          (sum, row) => sum + toAmount(row.pph21_kelebihan_bayar),
          0,
        ),
      };
    }

    return {
      asn: bpjsRows.reduce((sum, row) => sum + row.jumlah_asn, 0),
      primary: bpjsRows.reduce((sum, row) => sum + toAmount(row.total_bpjs), 0),
      secondary: bpjsRows.reduce((sum, row) => sum + toAmount(row.bpjs_apbd_4pct), 0),
    };
  }, [bpjsRows, pphRows, tab, tppRows]);

  const tppColumns = useMemo<ColumnDef<MonitoringTppRow>[]>(
    () => [
      {
        id: 'no',
        header: () => t('monitoring.no'),
        size: 42,
        cell: ({ row }) => <span className="font-mono-num text-content-muted">{row.index + 1}</span>,
      },
      {
        id: 'unit_id',
        header: () => t('monitoring.columns.unit'),
        size: 110,
        cell: ({ row }) => <span className="font-mono-num font-medium">{row.original.unit_id}</span>,
      },
      {
        id: 'nama_unit',
        header: () => t('monitoring.columns.nama'),
        size: 200,
        cell: ({ row }) => <span>{row.original.nama_unit ?? '-'}</span>,
      },
      {
        id: 'jumlah_asn',
        header: () => t('monitoring.columns.asn'),
        size: 90,
        cell: ({ row }) => <span className="font-mono-num">{row.original.jumlah_asn}</span>,
      },
      {
        id: 'tpp_bruto',
        header: () => t('monitoring.columns.bruto'),
        size: 140,
        cell: ({ row }) => <span className="font-mono-num">{formatMoney(row.original.tpp_bruto)}</span>,
      },
      {
        id: 'tpp_diperhitungkan',
        header: () => t('monitoring.columns.diperhitungkan'),
        size: 150,
        cell: ({ row }) => (
          <span className="font-mono-num">{formatMoney(row.original.tpp_diperhitungkan)}</span>
        ),
      },
      {
        id: 'tpp_diterima',
        header: () => t('monitoring.columns.diterima'),
        size: 140,
        cell: ({ row }) => (
          <span className="font-mono-num font-semibold text-accent">
            {formatMoney(row.original.tpp_diterima)}
          </span>
        ),
      },
    ],
    [t],
  );

  const pphColumns = useMemo<ColumnDef<MonitoringPph21Row>[]>(
    () => [
      {
        id: 'no',
        header: () => t('monitoring.no'),
        size: 42,
        cell: ({ row }) => <span className="font-mono-num text-content-muted">{row.index + 1}</span>,
      },
      {
        id: 'unit_id',
        header: () => t('monitoring.columns.unit'),
        size: 110,
        cell: ({ row }) => <span className="font-mono-num font-medium">{row.original.unit_id}</span>,
      },
      {
        id: 'nama_unit',
        header: () => t('monitoring.columns.nama'),
        size: 200,
        cell: ({ row }) => <span>{row.original.nama_unit ?? '-'}</span>,
      },
      {
        id: 'jumlah_asn',
        header: () => t('monitoring.columns.asn'),
        size: 90,
        cell: ({ row }) => <span className="font-mono-num">{row.original.jumlah_asn}</span>,
      },
      {
        id: 'pph21_tpp',
        header: () => t('monitoring.columns.pphTpp'),
        size: 130,
        cell: ({ row }) => <span className="font-mono-num">{formatMoney(row.original.pph21_tpp)}</span>,
      },
      {
        id: 'pph21_final_jaspel',
        header: () => t('monitoring.columns.pphFinal'),
        size: 130,
        cell: ({ row }) => (
          <span className="font-mono-num">{formatMoney(row.original.pph21_final_jaspel)}</span>
        ),
      },
      {
        id: 'pph21_kelebihan_bayar',
        header: () => t('monitoring.columns.kelebihan'),
        size: 130,
        cell: ({ row }) => (
          <span className="font-mono-num">{formatMoney(row.original.pph21_kelebihan_bayar)}</span>
        ),
      },
      {
        id: 'total_pph21',
        header: () => t('monitoring.columns.total'),
        size: 140,
        cell: ({ row }) => (
          <span className="font-mono-num font-semibold text-accent">
            {formatMoney(row.original.total_pph21)}
          </span>
        ),
      },
    ],
    [t],
  );

  const bpjsColumns = useMemo<ColumnDef<MonitoringBpjsRow>[]>(
    () => [
      {
        id: 'no',
        header: () => t('monitoring.no'),
        size: 42,
        cell: ({ row }) => <span className="font-mono-num text-content-muted">{row.index + 1}</span>,
      },
      {
        id: 'unit_id',
        header: () => t('monitoring.columns.unit'),
        size: 110,
        cell: ({ row }) => <span className="font-mono-num font-medium">{row.original.unit_id}</span>,
      },
      {
        id: 'nama_unit',
        header: () => t('monitoring.columns.nama'),
        size: 200,
        cell: ({ row }) => <span>{row.original.nama_unit ?? '-'}</span>,
      },
      {
        id: 'jumlah_asn',
        header: () => t('monitoring.columns.asn'),
        size: 90,
        cell: ({ row }) => <span className="font-mono-num">{row.original.jumlah_asn}</span>,
      },
      {
        id: 'bpjs_ppu_1pct',
        header: () => t('monitoring.columns.ppu'),
        size: 130,
        cell: ({ row }) => (
          <span className="font-mono-num">{formatMoney(row.original.bpjs_ppu_1pct)}</span>
        ),
      },
      {
        id: 'bpjs_apbd_4pct',
        header: () => t('monitoring.columns.apbd'),
        size: 130,
        cell: ({ row }) => (
          <span className="font-mono-num">{formatMoney(row.original.bpjs_apbd_4pct)}</span>
        ),
      },
      {
        id: 'total_bpjs',
        header: () => t('monitoring.columns.total'),
        size: 140,
        cell: ({ row }) => (
          <span className="font-mono-num font-semibold text-accent">
            {formatMoney(row.original.total_bpjs)}
          </span>
        ),
      },
    ],
    [t],
  );

  const activeQuery = tab === 'tpp' ? tppQuery : tab === 'pph21' ? pphQuery : bpjsQuery;
  const isError = tppQuery.isError || pphQuery.isError || bpjsQuery.isError;

  const handleDownload = async (path: string, filename: string) => {
    setDownloading(true);

    try {
      await downloadFile(path, filename);
    } catch (error) {
      toast({
        variant: 'error',
        title: t('toast.error'),
        description: error instanceof Error ? error.message : String(error),
      });
    } finally {
      setDownloading(false);
    }
  };

  const refetchAll = () => {
    void tppQuery.refetch();
    void pphQuery.refetch();
    void bpjsQuery.refetch();
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="text-page-title text-content-primary">{t('monitoring.title')}</h1>
          <p className="mt-0.5 max-w-3xl text-[12px] leading-relaxed text-content-secondary">
            {t('monitoring.description')}
          </p>
        </div>

        <div className="flex flex-wrap items-end gap-2">
          <label className="block">
            <span className="label">{t('monitoring.periode')}</span>
            <input
              type="month"
              value={periode}
              onChange={(event) => setPeriode(event.target.value)}
              className="input h-[30px] w-[140px] font-mono-num"
            />
          </label>
          <label className="block">
            <span className="label">{t('monitoring.unitId')}</span>
            <input
              value={unitId}
              onChange={(event) => setUnitId(event.target.value.toUpperCase())}
              className="input h-[30px] w-[130px] font-mono-num"
              placeholder={t('monitoring.unitPlaceholder')}
            />
          </label>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-1 border-b border-rule" role="tablist">
        {TABS.map((item) => {
          const active = tab === item.key;

          return (
            <button
              key={item.key}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setTab(item.key)}
              className={cn(
                '-mb-px border-b-2 px-2.5 py-1.5 text-[12px] font-medium transition-colors duration-[120ms]',
                active
                  ? 'border-accent text-accent'
                  : 'border-transparent text-content-muted hover:text-content-primary',
              )}
            >
              {t(item.labelKey)}
            </button>
          );
        })}
      </div>

      <div className="grid gap-2 sm:grid-cols-3">
        <div className="rounded-md border border-rule bg-surface px-3 py-2">
          <p className="text-[10.5px] uppercase tracking-[0.05em] text-content-muted">
            {t('monitoring.totalAsn')}
          </p>
          <p className="font-mono-num text-[16px] font-bold">{totals.asn}</p>
        </div>
        <div className="rounded-md border border-rule bg-surface px-3 py-2">
          <p className="text-[10.5px] uppercase tracking-[0.05em] text-content-muted">
            {tab === 'tpp'
              ? t('monitoring.totalBruto')
              : tab === 'pph21'
                ? t('monitoring.totalPph')
                : t('monitoring.totalBpjs')}
          </p>
          <p className="font-mono-num text-[16px] font-bold">Rp {formatMoney(totals.primary)}</p>
        </div>
        <div className="rounded-md border border-rule bg-accent-subtle px-3 py-2">
          <p className="text-[10.5px] uppercase tracking-[0.05em] text-content-muted">
            {tab === 'tpp'
              ? t('monitoring.totalDiterima')
              : tab === 'pph21'
                ? t('monitoring.totalKelebihan')
                : t('monitoring.totalApbd')}
          </p>
          <p className="font-mono-num text-[16px] font-bold text-accent">
            Rp {formatMoney(totals.secondary)}
          </p>
        </div>
      </div>

      <LedgerPanel
        title={t('monitoring.panelTitle')}
        description={t('monitoring.panelDescription', {
          count: tab === 'tpp' ? tppRows.length : tab === 'pph21' ? pphRows.length : bpjsRows.length,
        })}
        actions={<Badge variant="neutral">{t('monitoring.records', { count: totals.asn })}</Badge>}
        bodyClassName="p-0"
      >
        <DockedToolbar
          trailing={
            <>
              <DockedToolbarButton
                icon={FileDown}
                onClick={() =>
                  void handleDownload(
                    `/exports/bruto-xlsx${buildQueryString({
                      periode,
                      unit_id: unitId.trim().toUpperCase(),
                    })}`,
                    `TPP-Bruto-${unitId || 'SEMUA'}-${periode}.xlsx`,
                  )
                }
                disabled={downloading}
              >
                {t('monitoring.exportBruto')}
              </DockedToolbarButton>
              <DockedToolbarButton
                icon={FileText}
                onClick={() =>
                  void handleDownload(
                    `/exports/disiplin${buildQueryString({
                      periode,
                      unit_id: unitId.trim().toUpperCase(),
                      format: 'xlsx',
                    })}`,
                    `Disiplin-Kinerja-${unitId || 'SEMUA'}-${periode}.xlsx`,
                  )
                }
                disabled={downloading}
              >
                {t('monitoring.exportDisiplin')}
              </DockedToolbarButton>
              <DockedToolbarButton
                icon={RefreshCw}
                onClick={refetchAll}
                disabled={activeQuery.isFetching}
              >
                {t('monitoring.refresh')}
              </DockedToolbarButton>
            </>
          }
        />

        {activeQuery.isLoading ? (
          <div className="p-3">
            <SkeletonTable rows={6} columns={7} />
          </div>
        ) : isError ? (
          <div className="flex flex-col items-center gap-2 p-8 text-center">
            <AlertCircle
              className="h-6 w-6"
              style={{ color: 'var(--color-danger)' }}
              aria-hidden="true"
            />
            <p className="text-[12.5px] text-content-secondary">{t('monitoring.loadError')}</p>
            <button type="button" className="btn" onClick={refetchAll}>
              {t('monitoring.refresh')}
            </button>
          </div>
        ) : tab === 'tpp' ? (
          <CompactDataGrid<MonitoringTppRow>
            data={tppRows}
            columns={tppColumns}
            getRowId={(row) => row.unit_id}
            initialPageSize={10}
            emptyMessage={t('monitoring.empty')}
          />
        ) : tab === 'pph21' ? (
          <CompactDataGrid<MonitoringPph21Row>
            data={pphRows}
            columns={pphColumns}
            getRowId={(row) => row.unit_id}
            initialPageSize={10}
            emptyMessage={t('monitoring.empty')}
          />
        ) : (
          <CompactDataGrid<MonitoringBpjsRow>
            data={bpjsRows}
            columns={bpjsColumns}
            getRowId={(row) => row.unit_id}
            initialPageSize={10}
            emptyMessage={t('monitoring.empty')}
          />
        )}
      </LedgerPanel>
    </div>
  );
}
