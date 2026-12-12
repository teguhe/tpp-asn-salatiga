import { useMemo, useState } from 'react';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { ColumnDef } from '@tanstack/react-table';
import { Pencil, RefreshCw } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import {
  CompactDataGrid,
  DockedToolbar,
  DockedToolbarButton,
  LedgerPanel,
} from '@/components/ledger';
import { Badge } from '@/components/ui/Badge';
import { Modal } from '@/components/ui/Modal';
import { useToast } from '@/context/ToastContext';
import { api, ApiError } from '@/lib/api';
import { formatDateTime } from '@/lib/format';
import { formatMoney, getCurrentPeriod } from '@/lib/tppBesaran';
import type {
  CalculationParameterRow,
  CalculationParameterUpdate,
} from '@/types/setting';

interface ParamForm {
  tl1: string;
  tl2: string;
  tl3: string;
  tl4: string;
  psw1: string;
  psw2: string;
  psw3: string;
  psw4: string;
  tmk: string;
  hukdis_ringan: string;
  hukdis_sedang: string;
  hukdis_berat: string;
  cuti_sakit_pct: string;
  nrb_pct: string;
  is_nrb_active: boolean;
  bpjs_max_cap: string;
  thr_13_policy_pct: string;
  is_pph_dtp: boolean;
  is_bpjs_exempt: boolean;
  attendance_below_50_enabled: boolean;
}

function formFromRow(row: CalculationParameterRow): ParamForm {
  return {
    tl1: row.tl1,
    tl2: row.tl2,
    tl3: row.tl3,
    tl4: row.tl4,
    psw1: row.psw1,
    psw2: row.psw2,
    psw3: row.psw3,
    psw4: row.psw4,
    tmk: row.tmk,
    hukdis_ringan: row.hukdis_ringan,
    hukdis_sedang: row.hukdis_sedang,
    hukdis_berat: row.hukdis_berat,
    cuti_sakit_pct: row.cuti_sakit_pct,
    nrb_pct: row.nrb_pct,
    is_nrb_active: row.is_nrb_active,
    bpjs_max_cap: row.bpjs_max_cap,
    thr_13_policy_pct: row.thr_13_policy_pct,
    is_pph_dtp: row.is_pph_dtp,
    is_bpjs_exempt: row.is_bpjs_exempt,
    attendance_below_50_enabled: row.attendance_below_50_enabled,
  };
}

/** Tab Parameter Perhitungan (TL/PSW/TMK, Hukdis, NRB, BPJS cap, THR). */
export function ParameterTab() {
  const { t } = useTranslation();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const [periode, setPeriode] = useState(getCurrentPeriod);
  const [editing, setEditing] = useState<CalculationParameterRow | null>(null);
  const [form, setForm] = useState<ParamForm | null>(null);

  const paramsQuery = useQuery({
    queryKey: ['calc-parameters', periode],
    queryFn: () =>
      api.get<CalculationParameterRow[]>(`/settings/parameters?periode=${periode}`),
    placeholderData: (previousData) => previousData,
  });

  const rows = useMemo(() => paramsQuery.data ?? [], [paramsQuery.data]);

  const saveMutation = useMutation({
    mutationFn: () => {
      if (!editing || !form) {
        return Promise.resolve(null);
      }

      const payload: CalculationParameterUpdate = {
        tl1: form.tl1,
        tl2: form.tl2,
        tl3: form.tl3,
        tl4: form.tl4,
        psw1: form.psw1,
        psw2: form.psw2,
        psw3: form.psw3,
        psw4: form.psw4,
        tmk: form.tmk,
        hukdis_ringan: form.hukdis_ringan,
        hukdis_sedang: form.hukdis_sedang,
        hukdis_berat: form.hukdis_berat,
        cuti_sakit_pct: form.cuti_sakit_pct,
        nrb_pct: form.nrb_pct,
        is_nrb_active: form.is_nrb_active,
        bpjs_max_cap: form.bpjs_max_cap,
        thr_13_policy_pct: form.thr_13_policy_pct,
        is_pph_dtp: form.is_pph_dtp,
        is_bpjs_exempt: form.is_bpjs_exempt,
        attendance_below_50_enabled: form.attendance_below_50_enabled,
      };

      return api.put<CalculationParameterRow>(
        `/settings/parameters/${editing.periode}`,
        payload,
      );
    },
    onSuccess: () => {
      setEditing(null);
      void queryClient.invalidateQueries({ queryKey: ['calc-parameters'] });
      toast({ variant: 'success', title: t('setting.parameter.saved') });
    },
    onError: (error) => {
      toast({
        variant: 'error',
        title: t('toast.error'),
        description: error instanceof ApiError ? error.message : String(error),
      });
    },
  });

  const columns = useMemo<ColumnDef<CalculationParameterRow>[]>(
    () => [
      {
        id: 'periode',
        header: () => t('setting.parameter.columns.periode'),
        size: 96,
        cell: ({ row }) => <span className="font-mono-num">{row.original.periode}</span>,
      },
      {
        id: 'tl',
        header: () => t('setting.parameter.columns.tl'),
        size: 120,
        cell: ({ row }) => (
          <span className="font-mono-num text-[11px]">
            {[row.original.tl1, row.original.tl2, row.original.tl3, row.original.tl4].join('/')}
          </span>
        ),
      },
      {
        id: 'psw',
        header: () => t('setting.parameter.columns.psw'),
        size: 140,
        cell: ({ row }) => (
          <span className="font-mono-num text-[11px]">
            {[row.original.psw1, row.original.psw2, row.original.psw3, row.original.psw4].join('/')}
          </span>
        ),
      },
      {
        id: 'tmk',
        header: () => t('setting.parameter.columns.tmk'),
        size: 70,
        cell: ({ row }) => <span className="font-mono-num">{row.original.tmk}</span>,
      },
      {
        id: 'hukdis',
        header: () => t('setting.parameter.columns.hukdis'),
        size: 130,
        cell: ({ row }) => (
          <span className="font-mono-num text-[11px]">
            {[row.original.hukdis_ringan, row.original.hukdis_sedang, row.original.hukdis_berat].join('/')}
          </span>
        ),
      },
      {
        id: 'cuti',
        header: () => t('setting.parameter.columns.cuti'),
        size: 110,
        cell: ({ row }) => (
          <span className="font-mono-num">{Number(row.original.cuti_sakit_pct).toFixed(2)}%</span>
        ),
      },
      {
        id: 'nrb',
        header: () => t('setting.parameter.columns.nrb'),
        size: 130,
        cell: ({ row }) => (
          <span className="inline-flex items-center gap-1">
            <span className="font-mono-num">{Number(row.original.nrb_pct).toFixed(2)}%</span>
            <Badge variant={row.original.is_nrb_active ? 'warning' : 'neutral'}>
              {row.original.is_nrb_active ? t('setting.parameter.on') : t('setting.parameter.off')}
            </Badge>
          </span>
        ),
      },
      {
        id: 'bpjs_cap',
        header: () => t('setting.parameter.columns.bpjsCap'),
        size: 130,
        cell: ({ row }) => (
          <span className="font-mono-num">{formatMoney(row.original.bpjs_max_cap)}</span>
        ),
      },
      {
        id: 'thr',
        header: () => t('setting.parameter.columns.thr'),
        size: 100,
        cell: ({ row }) => (
          <span className="font-mono-num">{Number(row.original.thr_13_policy_pct).toFixed(2)}%</span>
        ),
      },
      {
        id: 'flags',
        header: () => t('setting.parameter.columns.flags'),
        size: 150,
        cell: ({ row }) => (
          <span className="flex flex-wrap gap-1">
            {row.original.is_pph_dtp ? <Badge variant="info">DTP</Badge> : null}
            {row.original.is_bpjs_exempt ? <Badge variant="warning">BPJS EXEMPT</Badge> : null}
            {row.original.attendance_below_50_enabled ? (
              <Badge variant="neutral">&lt;50%</Badge>
            ) : null}
          </span>
        ),
      },
      {
        id: 'updated_at',
        header: () => t('setting.parameter.columns.updated'),
        size: 130,
        cell: ({ row }) => (
          <span className="font-mono-num text-[11px]">
            {row.original.updated_at ? formatDateTime(row.original.updated_at) : '-'}
          </span>
        ),
      },
      {
        id: 'aksi',
        header: () => <span className="sr-only">{t('common.actions')}</span>,
        size: 60,
        enableSorting: false,
        cell: ({ row }) => (
          <button
            type="button"
            className="btn-icon h-6 w-6"
            onClick={() => {
              setEditing(row.original);
              setForm(formFromRow(row.original));
            }}
            aria-label={t('common.edit')}
            title={t('common.edit')}
          >
            <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        ),
      },
    ],
     
    [t],
  );

  const numField = (key: keyof ParamForm, label: string) => (
    <label className="block" key={key}>
      <span className="label">{label}</span>
      <input
        type="number"
        step="0.01"
        min={0}
        value={form ? String(form[key]) : ''}
        onChange={(event) =>
          setForm((previous) => (previous ? { ...previous, [key]: event.target.value } : previous))
        }
        className="input font-mono-num"
      />
    </label>
  );

  return (
    <div className="space-y-3">
      <LedgerPanel
        title={t('setting.parameter.title')}
        description={t('setting.parameter.description')}
        actions={
          <label className="flex items-center gap-1.5">
            <span className="label">{t('setting.parameter.columns.periode')}</span>
            <input
              type="month"
              value={periode}
              onChange={(event) => setPeriode(event.target.value)}
              className="input h-[28px] w-[130px] font-mono-num"
            />
          </label>
        }
        bodyClassName="p-0"
      >
        <DockedToolbar
          trailing={
            <DockedToolbarButton
              icon={RefreshCw}
              onClick={() => void paramsQuery.refetch()}
              disabled={paramsQuery.isFetching}
            >
              {t('common.refresh')}
            </DockedToolbarButton>
          }
        />

        <CompactDataGrid<CalculationParameterRow>
          data={rows}
          columns={columns}
          frozenColumns={1}
          getRowId={(row) => row.periode}
          initialPageSize={10}
          emptyMessage={t('setting.parameter.empty')}
        />
      </LedgerPanel>

      <Modal
        open={editing !== null}
        onClose={() => setEditing(null)}
        title={t('setting.parameter.editTitle', { periode: editing?.periode ?? '' })}
        size="lg"
        footer={
          <>
            <button type="button" className="btn" onClick={() => setEditing(null)}>
              {t('common.cancel')}
            </button>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => saveMutation.mutate()}
              disabled={saveMutation.isPending}
            >
              {t('common.save')}
            </button>
          </>
        }
      >
        {form ? (
          <div className="grid gap-2 sm:grid-cols-4">
            {numField('tl1', 'TL1')}
            {numField('tl2', 'TL2')}
            {numField('tl3', 'TL3')}
            {numField('tl4', 'TL4')}
            {numField('psw1', 'PSW1')}
            {numField('psw2', 'PSW2')}
            {numField('psw3', 'PSW3')}
            {numField('psw4', 'PSW4')}
            {numField('tmk', 'TMK')}
            {numField('hukdis_ringan', t('setting.parameter.hukdisRingan'))}
            {numField('hukdis_sedang', t('setting.parameter.hukdisSedang'))}
            {numField('hukdis_berat', t('setting.parameter.hukdisBerat'))}
            {numField('cuti_sakit_pct', t('setting.parameter.cutiSakit'))}
            {numField('nrb_pct', t('setting.parameter.nrbPct'))}
            {numField('bpjs_max_cap', t('setting.parameter.bpjsCapField'))}
            {numField('thr_13_policy_pct', t('setting.parameter.thr'))}

            <label className="col-span-4 flex flex-wrap items-center gap-3 pt-1">
              <span className="text-[11.5px] font-medium text-content-secondary">
                {t('setting.parameter.toggles')}
              </span>
              {(
                [
                  ['is_nrb_active', t('setting.parameter.nrbActive')],
                  ['is_pph_dtp', 'PPh DTP'],
                  ['is_bpjs_exempt', 'BPJS Exempt'],
                  ['attendance_below_50_enabled', t('setting.parameter.below50')],
                ] as const
              ).map(([key, label]) => (
                <label key={key} className="flex items-center gap-1.5 text-[11.5px]">
                  <input
                    type="checkbox"
                    checked={Boolean(form[key])}
                    onChange={(event) =>
                      setForm((previous) =>
                        previous ? { ...previous, [key]: event.target.checked } : previous,
                      )
                    }
                    className="h-3.5 w-3.5"
                  />
                  {label}
                </label>
              ))}
            </label>
          </div>
        ) : null}
      </Modal>
    </div>
  );
}
