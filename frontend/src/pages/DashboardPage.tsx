import { useMemo, useState } from 'react';

import { useQuery } from '@tanstack/react-query';
import type { ColumnDef } from '@tanstack/react-table';
import {
  AlertCircle,
  ArrowRight,
  Banknote,
  CalendarDays,
  CalendarRange,
  HeartPulse,
  Lock,
  LockOpen,
  RefreshCw,
  ReceiptText,
  Users,
  Wallet,
} from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import {
  CompactDataGrid,
  DockedToolbar,
  DockedToolbarButton,
  LedgerPanel,
} from '@/components/ledger';
import { Badge } from '@/components/ui/Badge';
import { SkeletonTable } from '@/components/ui/SkeletonTable';
import { useAuth } from '@/context/AuthContext';
import { api, ApiError, buildQueryString } from '@/lib/api';
import { formatMoney, getCurrentPeriod } from '@/lib/tppBesaran';
import { cn } from '@/lib/utils';
import type {
  DashboardKpi,
  DashboardSummaryResponse,
  OpdProgressRow,
} from '@/types/dashboard';

const ROLE_VARIANT: Record<string, 'accent' | 'info' | 'success' | 'warning' | 'neutral'> = {
  super_admin: 'accent',
  admin_utama: 'info',
  admin_kota: 'success',
  admin_opd: 'warning',
  audit: 'neutral',
};

interface KpiCardProps {
  label: string;
  value: string;
  hint?: string;
  icon: typeof Users;
}

function KpiCard({ label, value, hint, icon: Icon }: KpiCardProps) {
  return (
    <div className="rounded-md border border-rule bg-surface px-3 py-2">
      <div className="flex items-center justify-between">
        <p className="text-[10.5px] font-semibold uppercase tracking-[0.05em] text-content-muted">
          {label}
        </p>
        <Icon className="h-3.5 w-3.5 text-content-muted" aria-hidden="true" />
      </div>
      <p className="mt-1 font-mono-num text-[17px] font-bold leading-tight text-content-primary">
        {value}
      </p>
      {hint ? <p className="mt-0.5 text-[10.5px] text-content-muted">{hint}</p> : null}
    </div>
  );
}

function StatCard({
  label,
  value,
  hint,
  icon: Icon,
  tone = 'default',
}: KpiCardProps & { tone?: 'default' | 'accent' | 'danger' }) {
  return (
    <div
      className={cn(
        'rounded-md border border-rule bg-surface px-3 py-2',
        tone === 'accent' && 'bg-accent-subtle/50',
      )}
    >
      <div className="flex items-center justify-between">
        <p className="text-[10.5px] font-semibold uppercase tracking-[0.05em] text-content-muted">
          {label}
        </p>
        <Icon className="h-3.5 w-3.5 text-content-muted" aria-hidden="true" />
      </div>
      <p
        className={cn(
          'mt-1 font-mono-num text-[15px] font-bold leading-tight',
          tone === 'accent' ? 'text-accent' : 'text-content-primary',
        )}
      >
        {value}
      </p>
      {hint ? <p className="mt-0.5 text-[10.5px] text-content-muted">{hint}</p> : null}
    </div>
  );
}

function ProgressPill({ percent }: { percent: number }) {
  const clamped = Math.max(0, Math.min(100, percent));

  return (
    <div className="flex items-center gap-1.5">
      <div className="h-1.5 w-16 overflow-hidden rounded-full bg-surface-alt">
        <div
          className="h-full rounded-full"
          style={{
            width: `${clamped}%`,
            backgroundColor: clamped >= 100 ? 'var(--color-success)' : 'var(--accent-primary)',
          }}
        />
      </div>
      <span className="font-mono-num text-[11px] text-content-secondary">
        {clamped.toFixed(2)}%
      </span>
    </div>
  );
}

/**
 * Dashboard utama (`prd.md` §4.1 / design.md §5.1).
 * Executive Context Strip + 4 KPI sistem + statistik realisasi +
 * progres pengajuan & pencairan per OPD.
 */
export function DashboardPage() {
  const { t } = useTranslation();
  const { user } = useAuth();

  const [periode, setPeriode] = useState(getCurrentPeriod);
  const [search, setSearch] = useState('');

  const summaryQuery = useQuery({
    queryKey: ['dashboard-summary', periode],
    queryFn: () =>
      api.get<DashboardSummaryResponse>(
        `/dashboard/summary${buildQueryString({ periode })}`,
      ),
  });

  const data = summaryQuery.data;
  const perOpd = useMemo(() => data?.per_opd ?? [], [data]);
  const filteredPerOpd = useMemo(() => {
    const keyword = search.trim().toLowerCase();

    if (!keyword) {
      return perOpd;
    }

    return perOpd.filter(
      (row) =>
        row.unit_id.toLowerCase().includes(keyword) ||
        (row.nama_unit ?? '').toLowerCase().includes(keyword),
    );
  }, [perOpd, search]);

  const totals = useMemo(
    () => ({
      bruto: filteredPerOpd.reduce((sum, row) => sum + Number(row.tpp_bruto || 0), 0),
      diterima: filteredPerOpd.reduce((sum, row) => sum + Number(row.tpp_diterima || 0), 0),
    }),
    [filteredPerOpd],
  );

  const columns = useMemo<ColumnDef<OpdProgressRow>[]>(
    () => [
      {
        id: 'no',
        header: () => t('dashboard.table.no'),
        size: 44,
        cell: ({ row }) => (
          <span className="font-mono-num text-content-muted">{row.index + 1}</span>
        ),
      },
      {
        id: 'unit_id',
        header: () => t('dashboard.table.kodeOpd'),
        size: 110,
        cell: ({ row }) => (
          <span className="font-mono-num font-medium">{row.original.unit_id}</span>
        ),
      },
      {
        id: 'nama_unit',
        header: () => t('dashboard.table.namaOpd'),
        size: 200,
        cell: ({ row }) => <span>{row.original.nama_unit ?? '-'}</span>,
      },
      {
        id: 'jumlah_pengajuan',
        header: () => t('dashboard.table.pengajuan'),
        size: 100,
        cell: ({ row }) => (
          <span className="font-mono-num">{row.original.jumlah_pengajuan}</span>
        ),
      },
      {
        id: 'jumlah_locked',
        header: () => t('dashboard.table.locked'),
        size: 90,
        cell: ({ row }) => (
          <span className="font-mono-num">{row.original.jumlah_locked}</span>
        ),
      },
      {
        id: 'jumlah_asn',
        header: () => t('dashboard.table.asn'),
        size: 90,
        cell: ({ row }) => <span className="font-mono-num">{row.original.jumlah_asn}</span>,
      },
      {
        id: 'tpp_bruto',
        header: () => t('dashboard.table.bruto'),
        size: 140,
        cell: ({ row }) => (
          <span className="font-mono-num">{formatMoney(row.original.tpp_bruto)}</span>
        ),
      },
      {
        id: 'tpp_diterima',
        header: () => t('dashboard.table.diterima'),
        size: 140,
        cell: ({ row }) => (
          <span className="font-mono-num text-accent">
            {formatMoney(row.original.tpp_diterima)}
          </span>
        ),
      },
      {
        id: 'persen_cair',
        header: () => t('dashboard.table.persenCair'),
        size: 140,
        cell: ({ row }) => (
          <ProgressPill percent={Number(row.original.persen_cair || 0)} />
        ),
      },
    ],
    [t],
  );

  if (summaryQuery.isLoading) {
    return (
      <div className="space-y-3">
        <div className="rounded-md border border-rule bg-surface p-4">
          <div className="skeleton h-4 w-64" />
          <div className="skeleton mt-2 h-3 w-96" />
        </div>
        <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 4 }).map((_, index) => (
            <div key={String(index)} className="skeleton h-20 rounded-md" />
          ))}
        </div>
        <SkeletonTable rows={6} columns={8} />
      </div>
    );
  }

  if (summaryQuery.isError || !data) {
    return (
      <div className="flex min-h-[50vh] flex-col items-center justify-center gap-3 text-center">
        <AlertCircle className="h-7 w-7" style={{ color: 'var(--color-danger)' }} aria-hidden="true" />
        <p className="max-w-md text-[12.5px] text-content-secondary">
          {summaryQuery.error instanceof ApiError
            ? summaryQuery.error.message
            : t('dashboard.loadError')}
        </p>
        <button type="button" className="btn" onClick={() => void summaryQuery.refetch()}>
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          {t('dashboard.refresh')}
        </button>
      </div>
    );
  }

  const kpi: DashboardKpi = data.kpi;
  const { context, stats } = data;

  return (
    <div className="space-y-3">
      {/* Executive Context Strip */}
      <section
        className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-rule bg-surface px-3 py-2.5"
        style={{ borderLeft: '4px solid var(--accent-primary)' }}
      >
        <div className="min-w-0">
          <h1 className="truncate text-page-title text-content-primary">
            {t('dashboard.greeting', { name: context.user_name || user?.fullName })}
          </h1>
          <p className="mt-0.5 max-w-3xl text-[12px] leading-relaxed text-content-secondary">
            {t('dashboard.subtitle')}
          </p>
          <div className="mt-1 flex flex-wrap items-center gap-1.5">
            <Badge variant={ROLE_VARIANT[context.role] ?? 'neutral'}>
              {t(`role.${context.role}`)}
            </Badge>
            {context.unit_id ? <Badge variant="neutral">{context.unit_id}</Badge> : null}
            <Badge variant={context.maintenance_mode ? 'danger' : 'success'} dot>
              {context.maintenance_mode ? t('dashboard.maintenanceOn') : t('dashboard.maintenanceOff')}
            </Badge>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <Badge variant="info" icon={<CalendarDays className="h-3 w-3" aria-hidden="true" />}>
            {t('app.activePeriod')}: <span className="font-mono-num">{context.periode}</span>
          </Badge>
          <Badge
            variant={context.ptkp_locked ? 'success' : 'warning'}
            icon={
              context.ptkp_locked ? (
                <Lock className="h-3 w-3" aria-hidden="true" />
              ) : (
                <LockOpen className="h-3 w-3" aria-hidden="true" />
              )
            }
            title={t('dashboard.ptkpHint', { tahun: context.ptkp_tahun })}
          >
            {t('dashboard.ptkpLabel', { tahun: context.ptkp_tahun })}:{' '}
            {context.ptkp_locked ? t('dashboard.locked') : t('dashboard.unlocked')}
          </Badge>

          <Link to="/proses/pengajuan" className="btn btn-primary">
            {t('dashboard.actions.pengajuan')}
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
          <Link to="/proses/pencairan" className="btn">
            {t('dashboard.actions.pencairan')}
          </Link>
        </div>
      </section>

      {/* 4 KPI Sistem */}
      <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          label={t('dashboard.kpi.users')}
          value={String(kpi.total_users)}
          hint={t('dashboard.kpi.usersHint', { active: kpi.active_users })}
          icon={Users}
        />
        <KpiCard
          label={t('dashboard.kpi.periods')}
          value={String(kpi.total_periods)}
          hint={t('dashboard.kpi.periodsHint')}
          icon={CalendarRange}
        />
        <KpiCard
          label={t('dashboard.kpi.firstPeriod')}
          value={kpi.first_period ?? '-'}
          hint={t('dashboard.kpi.firstPeriodHint')}
          icon={CalendarDays}
        />
        <KpiCard
          label={t('dashboard.kpi.lastPeriod')}
          value={kpi.last_period ?? '-'}
          hint={t('dashboard.kpi.lastPeriodHint', { max: context.max_period })}
          icon={CalendarDays}
        />
      </div>

      {/* Statistik realisasi */}
      <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label={t('dashboard.stats.bruto')}
          value={`Rp ${formatMoney(stats.total_tpp_bruto)}`}
          hint={t('dashboard.stats.brutoHint')}
          icon={Wallet}
        />
        <StatCard
          label={t('dashboard.stats.netto')}
          value={`Rp ${formatMoney(stats.total_tpp_netto)}`}
          hint={t('dashboard.stats.nettoHint')}
          icon={Banknote}
          tone="accent"
        />
        <StatCard
          label={t('dashboard.stats.pph21')}
          value={`Rp ${formatMoney(stats.total_pph21)}`}
          hint={t('dashboard.stats.pph21Hint')}
          icon={ReceiptText}
        />
        <StatCard
          label={t('dashboard.stats.bpjs')}
          value={`Rp ${formatMoney(Number(stats.total_bpjs_ppu) + Number(stats.total_bpjs_apbd))}`}
          hint={t('dashboard.stats.bpjsHint')}
          icon={HeartPulse}
        />
      </div>

      {/* Progres OPD */}
      <LedgerPanel
        title={t('dashboard.panel.title')}
        description={t('dashboard.panel.description', {
          locked: stats.jumlah_pengajuan_locked,
          total: stats.jumlah_pengajuan,
          cair: stats.jumlah_pencairan_approved,
        })}
        actions={
          <Badge variant="neutral">
            {t('dashboard.panel.totalOpd', { count: perOpd.length })}
          </Badge>
        }
        bodyClassName="p-0"
      >
        <DockedToolbar
          search={{
            value: search,
            onChange: setSearch,
            placeholder: t('dashboard.panel.searchPlaceholder'),
          }}
          trailing={
            <label className="flex items-center gap-1.5">
              <span className="text-[11px] text-content-muted">{t('besaran.periode')}</span>
              <input
                type="month"
                value={periode}
                onChange={(event) => setPeriode(event.target.value)}
                className="input h-[30px] w-[140px] font-mono-num"
                aria-label={t('besaran.periode')}
              />
            </label>
          }
        >
          <DockedToolbarButton
            icon={RefreshCw}
            onClick={() => void summaryQuery.refetch()}
            disabled={summaryQuery.isFetching}
          >
            {t('dashboard.refresh')}
          </DockedToolbarButton>
        </DockedToolbar>

        <CompactDataGrid<OpdProgressRow>
          data={filteredPerOpd}
          columns={columns}
          getRowId={(row) => row.unit_id}
          initialPageSize={10}
          emptyMessage={t('dashboard.panel.empty')}
          footer={
            <div className="flex flex-wrap items-center gap-x-6 gap-y-1">
              <span className="text-grid-header uppercase text-content-secondary">
                {t('grid.total')}
              </span>
              <span className="font-mono-num">
                {t('dashboard.stats.bruto')}: Rp {formatMoney(totals.bruto)}
              </span>
              <span className="font-mono-num" style={{ color: 'var(--accent-primary)' }}>
                {t('dashboard.stats.netto')}: Rp {formatMoney(totals.diterima)}
              </span>
            </div>
          }
        />
      </LedgerPanel>
    </div>
  );
}
