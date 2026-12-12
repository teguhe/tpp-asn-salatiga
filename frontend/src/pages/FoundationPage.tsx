import { useMemo } from 'react';

import type { ColumnDef } from '@tanstack/react-table';
import { CheckCircle2, LayoutGrid } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { CompactDataGrid } from '@/components/ledger';
import { LedgerPanel } from '@/components/ledger/LedgerPanel';
import { Badge } from '@/components/ui/Badge';
import { APP_META } from '@/config/app';
import { formatNumber, formatNip, formatRupiah } from '@/lib/format';

interface PreviewRow {
  id: string;
  nip: string;
  nama: string;
  bruto: number;
  netto: number;
  status: 'approved' | 'locked' | 'draft' | 'calculated';
}

const PREVIEW_DATA: PreviewRow[] = [
  {
    id: '1',
    nip: '198501122010011001',
    nama: 'Ahmad Fauzi, S.Kom.',
    bruto: 15896000,
    netto: 14250000,
    status: 'approved',
  },
  {
    id: '2',
    nip: '199003152015032002',
    nama: 'Siti Nurhaliza, S.E.',
    bruto: 12450000,
    netto: 11200000,
    status: 'locked',
  },
  {
    id: '3',
    nip: '198712202012041003',
    nama: 'Budi Santoso, S.Sos.',
    bruto: 9875000,
    netto: 8950000,
    status: 'calculated',
  },
  {
    id: '4',
    nip: '199505102019011004',
    nama: 'Dewi Lestari, S.Pd.',
    bruto: 8760000,
    netto: 7980000,
    status: 'draft',
  },
  {
    id: '5',
    nip: '199211282018031005',
    nama: 'Rizky Pratama, S.T.',
    bruto: 13500000,
    netto: 12100000,
    status: 'approved',
  },
];

const STATUS_VARIANT = {
  approved: 'success',
  locked: 'warning',
  calculated: 'info',
  draft: 'neutral',
} as const;

/**
 * Halaman status fondasi Phase 1.
 * Membuktikan App Shell, design token, dan komponen grid berjalan
 * sebelum halaman fungsional dibangun pada phase berikutnya.
 */
export function FoundationPage() {
  const { t } = useTranslation();

  const totalBruto = PREVIEW_DATA.reduce((total, row) => total + row.bruto, 0);
  const totalNetto = PREVIEW_DATA.reduce((total, row) => total + row.netto, 0);

  const columns = useMemo<ColumnDef<PreviewRow>[]>(
    () => [
      {
        id: 'no',
        header: () => t('preview.no'),
        size: 48,
        cell: ({ row }) => <span className="font-mono-num">{row.index + 1}</span>,
      },
      {
        id: 'nip',
        header: () => t('preview.nip'),
        size: 190,
        cell: ({ row }) => <span className="font-mono-num text-[11.5px]">{formatNip(row.original.nip)}</span>,
      },
      {
        id: 'nama',
        header: () => t('preview.nama'),
        size: 240,
        cell: ({ row }) => <span className="font-medium">{row.original.nama}</span>,
      },
      {
        id: 'bruto',
        header: () => t('preview.bruto'),
        size: 130,
        enableSorting: true,
        cell: ({ row }) => <span className="font-mono-num">{formatNumber(row.original.bruto)}</span>,
        meta: { align: 'right' },
      },
      {
        id: 'netto',
        header: () => t('preview.netto'),
        size: 130,
        enableSorting: true,
        cell: ({ row }) => (
          <span className="font-mono-num font-medium text-accent">{formatNumber(row.original.netto)}</span>
        ),
      },
      {
        id: 'status',
        header: () => t('preview.status'),
        size: 150,
        enableSorting: false,
        cell: ({ row }) => (
          <Badge variant={STATUS_VARIANT[row.original.status]}>
            {t(`badge.${row.original.status}`)}
          </Badge>
        ),
      },
    ],
    [t],
  );

  const foundationItems = [
    t('placeholder.foundationItems.tokens'),
    t('placeholder.foundationItems.shell'),
    t('placeholder.foundationItems.grid'),
    t('placeholder.foundationItems.feedback'),
    t('placeholder.foundationItems.print'),
  ];

  return (
    <div className="space-y-3">
      {/* Judul halaman */}
      <div>
        <h1 className="text-page-title text-content-primary">{t('placeholder.title')}</h1>
        <p className="mt-1 max-w-4xl text-[12.5px] leading-relaxed text-content-secondary">
          {t('placeholder.description')}
        </p>

        <div className="mt-2 flex flex-wrap items-center gap-1.5">
          <Badge variant="accent">{APP_META.name}</Badge>
          <Badge variant="info">v{APP_META.version}</Badge>
          <Badge variant="neutral">build {APP_META.build}</Badge>
        </div>
      </div>

      {/* Ringkasan fondasi */}
      <LedgerPanel
        title={t('placeholder.foundationHeading')}
        actions={<Badge variant="success">{t('badge.approved')}</Badge>}
      >
        <ul className="grid gap-1.5 p-3 sm:grid-cols-2 xl:grid-cols-3">
          {foundationItems.map((item) => (
            <li
              key={item}
              className="flex items-start gap-1.5 rounded-sm border border-rule bg-surface-alt/60 px-2 py-1.5 text-[12px] text-content-secondary"
            >
              <CheckCircle2
                className="mt-0.5 h-3.5 w-3.5 shrink-0"
                style={{ color: 'var(--color-success)' }}
                aria-hidden="true"
              />
              <span>{item}</span>
            </li>
          ))}
        </ul>
      </LedgerPanel>

      {/* Pratinjau grid */}
      <LedgerPanel
        title={t('preview.title')}
        description={t('preview.description')}
        actions={
          <Badge variant="neutral" icon={<LayoutGrid className="h-3 w-3" aria-hidden="true" />}>
            CompactDataGrid
          </Badge>
        }
        bodyClassName="p-0"
      >
        <CompactDataGrid<PreviewRow>
          data={PREVIEW_DATA}
          columns={columns}
          frozenColumns={3}
          initialPageSize={10}
          getRowId={(row) => row.id}
          footer={
            <div className="flex flex-wrap items-center gap-x-6 gap-y-1">
              <span className="text-grid-header uppercase text-content-secondary">
                {t('grid.total')}
              </span>
              <span className="font-mono-num">{formatRupiah(totalBruto)}</span>
              <span className="font-mono-num" style={{ color: 'var(--accent-primary)' }}>
                {formatRupiah(totalNetto)}
              </span>
            </div>
          }
        />
      </LedgerPanel>
    </div>
  );
}
